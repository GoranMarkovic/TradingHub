using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace TradingHub.Infrastructure.Migrations
{
    /// <inheritdoc />
    public partial class MultiTimeframe : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AddColumn<int>(
                name: "HourlyRsiFloor",
                table: "Bots",
                type: "integer",
                nullable: false,
                defaultValue: 50);

            migrationBuilder.AddColumn<bool>(
                name: "MultiTimeframe",
                table: "Bots",
                type: "boolean",
                nullable: false,
                defaultValue: false);

            migrationBuilder.AddColumn<int>(
                name: "ReducedStakePercent",
                table: "Bots",
                type: "integer",
                nullable: false,
                defaultValue: 50);

            migrationBuilder.AddColumn<decimal>(
                name: "VolatilityThreshold",
                table: "Bots",
                type: "numeric",
                nullable: false,
                defaultValue: 1m);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropColumn(
                name: "HourlyRsiFloor",
                table: "Bots");

            migrationBuilder.DropColumn(
                name: "MultiTimeframe",
                table: "Bots");

            migrationBuilder.DropColumn(
                name: "ReducedStakePercent",
                table: "Bots");

            migrationBuilder.DropColumn(
                name: "VolatilityThreshold",
                table: "Bots");
        }
    }
}

