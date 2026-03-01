import subprocess
import time
import socket
import atexit
import requests
import logging
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


class ServiceManager:

    def __init__(
        self,
        project_root: Path,
        bank_port: int = 8080,
        api_port: int = 8000,
    ):
        self.project_root = project_root
        self.bank_port = bank_port
        self.api_port = api_port
        self.bank_process = None
        self.api_process = None
        self._register_cleanup()

    def _register_cleanup(self):
        atexit.register(self.cleanup)

    def start_bank_simulator(self, timeout: int = 30) -> bool:
        try:
            # Stop any existing bank simulator first
            logger.info("Stopping any existing bank simulator...")
            subprocess.run(
                ["docker-compose", "down"],
                cwd=self.project_root,
                capture_output=True,
                timeout=10,
            )

            # Start bank simulator
            logger.info("Starting bank simulator...")
            result = subprocess.run(
                ["docker-compose", "up", "-d"],
                cwd=self.project_root,
                capture_output=True,
                text=True,
                timeout=10,
            )

            if result.returncode != 0:
                logger.error(f"Failed to start bank simulator: {result.stderr}")
                return False

            # Wait for service to be ready
            logger.info(f"Waiting for bank simulator on port {self.bank_port}...")
            return self._wait_for_service("localhost", self.bank_port, timeout)

        except (subprocess.TimeoutExpired, FileNotFoundError) as e:
            logger.error(f"Error starting bank simulator: {e}")
            return False

    def start_api_server(self, timeout: int = 30) -> bool:
        try:
            # Start API server
            logger.info("Starting FastAPI server...")
            self.api_process = subprocess.Popen(
                ["poetry", "run", "python", "main.py"],
                cwd=self.project_root,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )

            # Wait for service to be ready
            logger.info(f"Waiting for API server on port {self.api_port}...")
            return self._wait_for_service("localhost", self.api_port, timeout)

        except Exception as e:
            logger.error(f"Error starting API server: {e}")
            return False

    def _wait_for_service(self, host: str, port: int, timeout: int) -> bool:
        start_time = time.time()
        while time.time() - start_time < timeout:
            try:
                # Try TCP connection
                sock = socket.create_connection((host, port), timeout=1)
                sock.close()

                # For API server, also check HTTP health endpoint
                if port == self.api_port:
                    response = requests.get(f"http://{host}:{port}/", timeout=2)
                    if response.status_code == 200:
                        logger.info(f"Service on {host}:{port} is ready")
                        return True
                elif port == self.bank_port:
                    # Bank simulator doesn't have a health endpoint
                    # Just check if port is open
                    logger.info(f"Service on {host}:{port} is ready")
                    return True

            except (socket.error, requests.RequestException) as e:
                # Service not ready yet
                time.sleep(0.5)

        logger.warning(f"Service on {host}:{port} failed to start within {timeout} seconds")
        return False

    def cleanup(self):
        logger.info("Cleaning up services...")

        # Stop API server
        if self.api_process:
            logger.info("Stopping FastAPI server...")
            self.api_process.terminate()
            try:
                self.api_process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                logger.warning("Force killing FastAPI server...")
                self.api_process.kill()

        # Stop bank simulator
        logger.info("Stopping bank simulator...")
        subprocess.run(
            ["docker-compose", "down"],
            cwd=self.project_root,
            capture_output=True,
            timeout=10,
        )

        logger.info("Cleanup completed")