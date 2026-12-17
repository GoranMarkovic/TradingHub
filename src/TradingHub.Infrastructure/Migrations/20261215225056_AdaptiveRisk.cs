using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace TradingHub.Infrastructure.Migrations
{
    /// <inheritdoc />
    public partial class AdaptiveRisk : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AddColumn<bool>(
                name: "AdaptiveAtr",
                table: "Bots",
                type: "boolean",
                nullable: false,
                defaultValue: false);

            migrationBuilder.AddColumn<int>(
                name: "LossCooldownCandles",
                table: "Bots",
                type: "integer",
                nullable: false,
                defaultValue: 0);

            migrationBuilder.AddColumn<bool>(
                name: "SignalReset",
                table: "Bots",
                type: "boolean",
                nullable: false,
                defaultValue: false);

            migrationBuilder.AddColumn<decimal>(
                name: "TrailStartPercent",
                table: "Bots",
                type: "numeric",
                nullable: false,
                defaultValue: 0m);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropColumn(
                name: "AdaptiveAtr",
                table: "Bots");

            migrationBuilder.DropColumn(
                name: "LossCooldownCandles",
                table: "Bots");

            migrationBuilder.DropColumn(
                name: "SignalReset",
                table: "Bots");

            migrationBuilder.DropColumn(
                name: "TrailStartPercent",
                table: "Bots");
        }
    }
}
