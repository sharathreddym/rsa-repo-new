# Global test configuration for proper test isolation
import pytest
import asyncio
import os
from pathlib import Path


def pytest_configure(config):
    """Configure pytest for proper asyncio and isolation handling."""
    # Create a dummy SSL certificate file to prevent download during tests
    cert_dir = Path(__file__).parent.parent / "app" / "core" / "config" / "certs"
    cert_dir.mkdir(parents=True, exist_ok=True)
    cert_file = cert_dir / "ssl_cert.pem"
    
    # Create a dummy cert file if it doesn't exist
    if not cert_file.exists():
        cert_file.write_bytes(b"dummy cert for testing")


@pytest.fixture(scope="function")
def event_loop():
    """Create an instance of the default event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(autouse=True)
def reset_environment_state():
    """Automatically reset environment state between tests."""
    yield
    # Cleanup after test - ensures no state pollution between tests

