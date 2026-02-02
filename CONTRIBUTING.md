# Contributing to compliance-mas

Thank you for your interest in contributing to compliance-mas!

## Development Setup

1. Fork the repository
2. Clone your fork:
   ```bash
   git clone https://github.com/YOUR_USERNAME/compliance-mas.git
   cd compliance-mas
   ```
3. Install development dependencies:
   ```bash
   pip install -e ".[dev]"
   ```

## Development Workflow

1. Create a new branch for your feature or bugfix:
   ```bash
   git checkout -b feature/your-feature-name
   ```

2. Make your changes and ensure tests pass:
   ```bash
   pytest
   ```

3. Format and lint your code:
   ```bash
   black src tests
   ruff check src tests
   mypy src
   ```

4. Commit your changes with a clear commit message

5. Push to your fork and submit a pull request

## Code Style

- We use `black` for code formatting
- We use `ruff` for linting
- We use `mypy` for type checking
- Follow PEP 8 conventions
- Add type hints to all functions

## Testing

- Write tests for new features
- Ensure all tests pass before submitting PR
- Aim for high test coverage

## Pull Request Guidelines

- Keep changes focused and atomic
- Update documentation as needed
- Add tests for new functionality
- Ensure CI passes

Thank you for contributing!
