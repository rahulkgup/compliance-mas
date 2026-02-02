# compliance-mas

[![CI](https://github.com/rahulkgup/compliance-mas/actions/workflows/ci.yml/badge.svg)](https://github.com/rahulkgup/compliance-mas/actions/workflows/ci.yml)

A compliance-aware memory system for multi-agent LLM applications.

## Overview

`compliance-mas` provides a flexible memory management system designed for multi-agent LLM applications with built-in compliance and data governance capabilities. It helps ensure that agent memory adheres to organizational policies, privacy regulations, and data retention requirements.

## Features

- **Compliance-Aware Memory**: Store and retrieve memory entries with compliance validation
- **Flexible Policy Engine**: Define custom compliance policies with tags, patterns, and retention rules
- **Pluggable Storage**: Support for different storage backends via protocol-based interface
- **Type-Safe**: Full type hints and mypy support
- **Well-Tested**: Comprehensive test coverage

## Installation

```bash
pip install compliance-mas
```

For development:

```bash
pip install compliance-mas[dev]
```

## Quick Start

```python
from compliance_mas import ComplianceMemory, MemoryEntry, CompliancePolicy

# Create a compliance policy
policy = CompliancePolicy(
    required_tags={"reviewed"},
    blocked_patterns=["password", "ssn"],
    retention_days=90
)

# Initialize the memory system
memory = ComplianceMemory(policy=policy)

# Add a memory entry
entry = MemoryEntry(
    id="entry-1",
    content="User requested product information",
    compliance_tags=["reviewed", "public"]
)

memory.add(entry)

# Retrieve entries
retrieved = memory.get("entry-1")
all_entries = memory.list()
```

## CLI Usage

```bash
# Show version
compliance-mas version

# Get help
compliance-mas --help
```

## Development

### Setup

```bash
# Clone the repository
git clone https://github.com/rahulkgup/compliance-mas.git
cd compliance-mas

# Install dependencies
pip install -e ".[dev]"
```

### Running Tests

```bash
pytest
```

### Code Quality

```bash
# Format code
black src tests

# Lint
ruff check src tests

# Type check
mypy src
```

## Project Structure

```
compliance-mas/
├── src/
│   └── compliance_mas/
│       ├── __init__.py
│       ├── cli.py
│       └── core/
│           ├── __init__.py
│           ├── memory.py
│           ├── policy.py
│           └── store.py
├── tests/
│   ├── test_memory.py
│   ├── test_policy.py
│   └── test_store.py
├── pyproject.toml
└── README.md
```

## License

MIT

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.
