using Microsoft.AspNetCore.Identity.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore;
namespace TradingHub;
public class HubDb(DbContextOptions<HubDb> options):IdentityDbContext(options)
{
    public DbSet<Bot> Bots => Set<Bot>();
    public DbSet<Run> Runs => Set<Run>();
    public DbSet<Point> Points => Set<Point>();
    public DbSet<Audit> Logs => Set<Audit>();
    protected override void OnModelCreating(ModelBuilder model)
    {
        base.OnModelCreating(model);
        // Settings are inserted once. Editing creates a new bot.
        model.Entity<Bot>().Property(b=>b.Parameters)
            .HasConversion(
                p=>System.Text.Json.JsonSerializer.Serialize(p,(System.Text.Json.JsonSerializerOptions?)null),
                s=>System.Text.Json.JsonSerializer.Deserialize<Dictionary<string,decimal>>(s,(System.Text.Json.JsonSerializerOptions?)null)!)
            .HasDefaultValueSql("'{}'")
            .Metadata.SetValueComparer(new Microsoft.EntityFrameworkCore.ChangeTracking.ValueComparer<Dictionary<string,decimal>>(
                (a,b)=>a!.OrderBy(x=>x.Key).SequenceEqual(b!.OrderBy(x=>x.Key)),
                v=>v.Count,
                v=>new Dictionary<string,decimal>(v)));
        model.Entity<Run>().HasIndex(r=>r.Slot).IsUnique();
        model.Entity<Point>().HasIndex(p=>new {p.RunId,p.At});
    }
}
