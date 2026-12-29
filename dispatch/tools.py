"""Read-only Model Context Protocol server. No booking tool is exposed."""

from mcp.server.fastmcp import FastMCP

from .market import Skill, board, offers

server = FastMCP("dispatch-lab", log_level="ERROR")


@server.tool()
def read_shift() -> dict[str, object]:
    """List simultaneous visits, required skills and the synthetic roster."""
    return board()


@server.tool()
def inspect_routes(skill: Skill) -> dict[str, object]:
    """Fetch qualified regular routes within the arrival deadline for one skill."""
    return {"routes": offers(skill)}


@server.tool()
def reserve_routes() -> dict[str, object]:
    """Check quotes for the reserve engineer without committing an assignment."""
    return {"routes": offers(reserve=True)}


if __name__ == "__main__":
    server.run(transport="stdio")
