"""Exec a CI test process with a fixed address-space budget; inherited by its children."""
import os
import resource
import sys


def main():
    memory_mb = int(sys.argv[1])
    if memory_mb < 256:
        raise SystemExit('Memory budget must be at least 256 MiB')
    limit = memory_mb * 1024 * 1024
    resource.setrlimit(resource.RLIMIT_AS, (limit, limit))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.execvp(sys.argv[2], sys.argv[2:])


if __name__ == '__main__':
    main()
