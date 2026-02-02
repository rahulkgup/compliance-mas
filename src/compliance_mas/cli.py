"""Command-line interface for compliance-mas."""

import sys
from typing import Optional


def main(args: Optional[list[str]] = None) -> int:
    """
    Main entry point for the CLI.

    Args:
        args: Command-line arguments (defaults to sys.argv[1:])

    Returns:
        Exit code (0 for success, non-zero for errors)
    """
    if args is None:
        args = sys.argv[1:]

    print("Compliance-MAS - Compliance-aware Memory System")
    print("Version: 0.1.0")
    print()

    if not args or args[0] in ["-h", "--help"]:
        print("Usage: compliance-mas [command]")
        print()
        print("Commands:")
        print("  version    Show version information")
        print("  help       Show this help message")
        print()
        print("For more information, visit:")
        print("https://github.com/rahulkgup/compliance-mas")
        return 0

    if args[0] == "version":
        print("compliance-mas version 0.1.0")
        return 0

    print(f"Unknown command: {args[0]}")
    print("Run 'compliance-mas --help' for usage information")
    return 1


if __name__ == "__main__":
    sys.exit(main())
