using TradingHub;
using TradingHub.Web;
using Microsoft.AspNetCore.Identity;
using Microsoft.EntityFrameworkCore;
using Microsoft.AspNetCore.Mvc;

var b=WebApplication.CreateBuilder(args);
var promotion=new Promotion(b.Configuration);
b.Services.AddSingleton(promotion);
b.Services.AddDbContextFactory<HubDb>(o=>o.UseNpgsql(b.Configuration["DB"]));
b.Services.AddIdentity<IdentityUser,IdentityRole>().AddEntityFrameworkStores<HubDb>();
b.Services.ConfigureApplicationCookie(o=>o.LoginPath="/login");
b.Services.AddRazorComponents().AddInteractiveServerComponents();
b.Services.AddCascadingAuthenticationState();
b.Services.AddSingleton<ITradingEngine,Engine>();
b.Services.AddHostedService<Sync>();
var app=b.Build();
if(!app.Environment.IsEnvironment("Design"))
{
    using var scope=app.Services.CreateScope();
    var db=scope.ServiceProvider.GetRequiredService<HubDb>();
    await db.Database.MigrateAsync();
    var users=scope.ServiceProvider.GetRequiredService<UserManager<IdentityUser>>();
    if(!await users.Users.AnyAsync())
    {
        var result=await users.CreateAsync(new IdentityUser("admin"),b.Configuration["ADMIN_PASSWORD"]??"");
        if(!result.Succeeded) throw new Exception("Set a strong ADMIN_PASSWORD");
    }
    if(!promotion.Production && !await db.Bots.AnyAsync())
    {
        db.Bots.Add(new Bot());
        await db.SaveChangesAsync();
    }
}
app.UseStaticFiles();
app.UseAuthentication();
app.UseAuthorization();
app.UseAntiforgery();
app.MapPost("/signin",async ([FromForm]string password,SignInManager<IdentityUser> auth)=>{
    var ok=await auth.PasswordSignInAsync("admin",password,false,true);
    return Results.Redirect(ok.Succeeded?"/":"/login?failed=true");
});
app.MapPost("/logout",async ([FromForm]string action,SignInManager<IdentityUser> auth)=>{
    await auth.SignOutAsync();
    return Results.Redirect("/login");
}).RequireAuthorization();
app.MapGet("/health",async (HubDb db)=>await db.Database.CanConnectAsync()?Results.Ok():Results.StatusCode(503));
app.MapRazorComponents<App>().AddInteractiveServerRenderMode();
await app.RunAsync();
