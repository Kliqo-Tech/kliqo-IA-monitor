import sys


if __name__ == "__main__":
    if sys.argv[1:] == ["--claude-status"]:
        from kliqo.claude_status import capture_status

        raise SystemExit(capture_status())

    from kliqo.app import main

    raise SystemExit(main())
