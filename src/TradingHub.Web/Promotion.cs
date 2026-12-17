using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace TradingHub.Web;

public record Evidence(string Profile,int Days,string End,decimal Return_pct,decimal Drawdown_pct,int Trades);
public record Approval(string Release,string Profile,string Config,Evidence[] Results);
public record Package(string Payload,string Signature);

public sealed class Promotion
{
    public bool Production { get; }
    public string Release { get; }
    readonly string root;
    readonly byte[] key;
    public string PublicKey { get; }

    public Promotion(IConfiguration settings)
    {
        Production=settings["HUB_MODE"] switch {
            "production"=>true, "development" or null=>false,
            _=>throw new InvalidOperationException("Unknown HUB_MODE")
        };
        root=settings["CONTROL"]??"/control";
        Release=settings["HUB_RELEASE"]??(Production?"":"v1.0.0");
        if(!Regex.IsMatch(Release,@"\Av\d+\.\d+\.\d+\z"))throw new InvalidOperationException("Set HUB_RELEASE");
        using var ec=ECDsa.Create(ECCurve.NamedCurves.nistP256);
        if(Production)
        {
            key=Convert.FromBase64String(settings["APPROVAL_PUBLIC_KEY"]??"");
            ec.ImportSubjectPublicKeyInfo(key,out _);
        }
        else
        {
            var dir=settings["SIGNING_DIR"]??Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile),".aspnet","DataProtection-Keys");
            Directory.CreateDirectory(dir);
            var file=Path.Combine(dir,"promotion.pk8");
            if(!File.Exists(file))
            {
                using var stream=new FileStream(file,FileMode.CreateNew,FileAccess.Write);
                stream.Write(ec.ExportPkcs8PrivateKey());
            }
            key=File.ReadAllBytes(file);
            ec.ImportPkcs8PrivateKey(key,out _);
        }
        PublicKey=Convert.ToBase64String(ec.ExportSubjectPublicKeyInfo());
    }

    static void Require(bool ok)
    {
        if(!ok)throw new InvalidDataException("Invalid approval");
    }

    Bot Preset(string profile,Evidence[] rows)
    {
        Require(rows.Length==4 && rows.Select(x=>x.Days).Order().SequenceEqual(new[]{90,180,365,1358}));
        Require(rows.All(x=>x.Profile==profile && x.End==rows[0].End && x.Trades>=10 &&
            x.Return_pct>0 && x.Drawdown_pct is >=0 and <=10));
        Require(DateOnly.TryParseExact(rows[0].End,"yyyy-MM-dd",out var end) && end<=DateOnly.FromDateTime(DateTime.UtcNow));
        var bot=profile switch {
            "V7"=>Jobs.Pulse(),"V7-Fast"=>Jobs.Pulse(0),"V7-Slow"=>Jobs.Pulse(2),
            "V7-Open"=>Jobs.Pulse(open:true),_=>throw new InvalidDataException()
        };
        bot.Name+=$" · {Release} · {rows[0].End}";
        Require(Trading.Valid(bot));
        return bot;
    }

    public Package Sign(string? studyRelease,string profile,Evidence[] rows)
    {
        if(Production)throw new InvalidOperationException();
        Require(studyRelease==Release);
        var config=JsonSerializer.Serialize(Preset(profile,rows));
        var payload=JsonSerializer.Serialize(new Approval(Release,profile,config,rows));
        using var ec=ECDsa.Create();
        ec.ImportPkcs8PrivateKey(key,out _);
        var signature=ec.SignData(Encoding.UTF8.GetBytes(payload),HashAlgorithmName.SHA256,DSASignatureFormat.Rfc3279DerSequence);
        return new(payload,Convert.ToBase64String(signature));
    }

    public Bot Verify(Package package)
    {
        using var ec=ECDsa.Create();
        ec.ImportSubjectPublicKeyInfo(Convert.FromBase64String(PublicKey),out _);
        Require(ec.VerifyData(Encoding.UTF8.GetBytes(package.Payload),Convert.FromBase64String(package.Signature),
            HashAlgorithmName.SHA256,DSASignatureFormat.Rfc3279DerSequence));
        var a=JsonSerializer.Deserialize<Approval>(package.Payload)!;
        Require(a.Release==Release);
        var bot=Preset(a.Profile,a.Results);
        Require(JsonSerializer.Serialize(bot)==a.Config);
        return bot;
    }

    string PathFor(Bot b)=>Path.Combine(root,Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(b.Name)))+".approved");

    public Bot Import(Package package)
    {
        Require(Production);
        var bot=Verify(package);
        var path=PathFor(bot);
        var temp=path+Guid.NewGuid();
        File.WriteAllText(temp,JsonSerializer.Serialize(package));
        File.Move(temp,path,true);
        return bot;
    }

    public Package? Proof(Bot bot)
    {
        try
        {
            var package=JsonSerializer.Deserialize<Package>(File.ReadAllText(PathFor(bot)))!;
            return JsonSerializer.Serialize(Verify(package))==JsonSerializer.Serialize(bot.Copy())?package:null;
        }
        catch(Exception e) when(e is IOException or InvalidDataException or CryptographicException or JsonException or FormatException or ArgumentException or NullReferenceException)
        {
            return null;
        }
    }
}

