using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace TradingHub.Infrastructure.Migrations
{
    /// <inheritdoc />
    public partial class StrategySettings : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AddColumn<string>(
                name: "Parameters",
                table: "Bots",
                type: "text",
                nullable: false,
                defaultValueSql: "'{}'");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropColumn(
                name: "Parameters",
                table: "Bots");
        }
    }
}
