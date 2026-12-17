using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace TradingHub.Infrastructure.Migrations
{
    /// <inheritdoc />
    public partial class MarketRiskControls : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AddColumn<decimal>(
                name: "AtrStopMultiple",
                table: "Bots",
                type: "numeric",
                nullable: false,
                defaultValue: 0m);

            migrationBuilder.AddColumn<bool>(
                name: "BtcFilter",
                table: "Bots",
                type: "boolean",
                nullable: false,
                defaultValue: false);

            migrationBuilder.AddColumn<int>(
                name: "CooldownCandles",
                table: "Bots",
                type: "integer",
                nullable: false,
                defaultValue: 0);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropColumn(
                name: "AtrStopMultiple",
                table: "Bots");

            migrationBuilder.DropColumn(
                name: "BtcFilter",
                table: "Bots");

            migrationBuilder.DropColumn(
                name: "CooldownCandles",
                table: "Bots");
        }
    }
}
