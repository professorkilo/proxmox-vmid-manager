#!/usr/bin/env python3
"""
Proxmox VMID Manager - Enhanced Setup & Dependency Checker
Automatically installs latest production versions from PyPI
"""

import sys
import subprocess
import importlib.util
import json
from urllib.request import urlopen, Request
from urllib.error import URLError

def check_python_version():
    """Check Python version"""
    if sys.version_info < (3, 7):
        print("❌ Python 3.7 or higher is required")
        print(f"   Current version: {sys.version}")
        sys.exit(1)
    print(f"✓ Python version: {sys.version.split()[0]}")

def get_latest_version(package_name):
    """Get latest version from PyPI"""
    try:
        url = f"https://pypi.org/pypi/{package_name}/json"
        req = Request(url, headers={'User-Agent': 'Proxmox-VMID-Manager-Setup'})
        with urlopen(req, timeout=5) as response:
            data = json.loads(response.read().decode())
            return data['info']['version']
    except (URLError, KeyError, json.JSONDecodeError):
        return None

def is_package_installed(package_name):
    """Check if a package is installed"""
    spec = importlib.util.find_spec(package_name)
    return spec is not None

def get_installed_version(package_name):
    """Get installed package version"""
    try:
        if package_name == 'dotenv':
            import dotenv
            return dotenv.__version__
        elif package_name == 'requests':
            import requests
            return requests.__version__
        elif package_name == 'urllib3':
            import urllib3
            return urllib3.__version__
        elif package_name == 'rich':
            import rich
            return rich.__version__
    except (ImportError, AttributeError):
        return None

def install_package(pip_name, version=None):
    """Install a package using pip"""
    if version:
        package = f"{pip_name}=={version}"
        print(f"Installing {pip_name} {version}...")
    else:
        package = pip_name
        print(f"Installing {pip_name} (latest)...")

    try:
        subprocess.check_call([
            sys.executable, "-m", "pip", "install", "--upgrade", package
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except subprocess.CalledProcessError:
        return False

def main():
    print("=" * 70)
    print("Proxmox VMID Manager - Enhanced Setup Script")
    print("=" * 70)
    print()

    # Check Python version
    check_python_version()
    print()

    # Required packages mapping (import name -> pip package name)
    required_packages = {
        'requests': 'requests',
        'urllib3': 'urllib3',
        'dotenv': 'python-dotenv',
        'rich': 'rich'
    }

    print("Checking dependencies and latest versions from PyPI...")
    print()

    package_status = {}

    for import_name, pip_name in required_packages.items():
        installed = is_package_installed(import_name)
        installed_ver = get_installed_version(import_name) if installed else None
        latest_ver = get_latest_version(pip_name)

        package_status[pip_name] = {
            'installed': installed,
            'installed_version': installed_ver,
            'latest_version': latest_ver,
            'needs_update': False
        }

        # Display status
        status_symbol = "✓" if installed else "✗"
        color_code = "32" if installed else "31"  # Green or Red

        print(f"\033[{color_code}m{status_symbol}\033[0m {pip_name:<20}", end="")

        if installed:
            print(f"Installed: {installed_ver or 'unknown':<10}", end="")
            if latest_ver:
                if installed_ver and installed_ver != latest_ver:
                    print(f"  Latest: \033[33m{latest_ver}\033[0m (update available)")
                    package_status[pip_name]['needs_update'] = True
                else:
                    print(f"  Latest: {latest_ver}")
            else:
                print("  (couldn't check latest)")
        else:
            if latest_ver:
                print(f"Latest: {latest_ver} (NOT INSTALLED)")
            else:
                print("NOT INSTALLED")

    print()

    # Count what needs to be done
    missing = [pkg for pkg, status in package_status.items() if not status['installed']]
    updates = [pkg for pkg, status in package_status.items() if status['needs_update']]

    if not missing and not updates:
        print("\033[32m✓ All dependencies are installed and up to date!\033[0m")
        print()
        print("Next steps:")
        print("1. Copy .env.example to .env: cp .env.example .env")
        print("2. Edit .env with your Proxmox host details")
        print("3. Run: python3 proxmox_vmid_manager.py")
        return

    # Show what needs to be done
    print("Action required:")
    if missing:
        print(f"  • {len(missing)} package(s) need to be installed")
    if updates:
        print(f"  • {len(updates)} package(s) have updates available")
    print()

    # Ask user what to do
    print("Options:")
    print("1. Install/update to latest versions (recommended)")
    print("2. Install missing packages only (keep current versions)")
    print("3. Exit (manual installation)")
    print()

    choice = input("Enter choice [1-3] (default: 1): ").strip() or "1"
    print()

    if choice == "3":
        print("Manual installation commands:")
        if missing:
            print(f"  pip install {' '.join(missing)}")
        if updates:
            print(f"  pip install --upgrade {' '.join(updates)}")
        return

    # Determine what to install
    to_install = []

    if choice == "1":
        # Install/update all to latest
        for pip_name, status in package_status.items():
            if not status['installed'] or status['needs_update']:
                to_install.append((pip_name, status['latest_version']))
    else:  # choice == "2"
        # Only install missing
        for pip_name in missing:
            to_install.append((pip_name, package_status[pip_name]['latest_version']))

    if to_install:
        print(f"Installing {len(to_install)} package(s)...")
        print()

        failed = []
        for pip_name, version in to_install:
            if install_package(pip_name, version):
                print(f"  \033[32m✓\033[0m {pip_name} {version or 'latest'}")
            else:
                print(f"  \033[31m✗\033[0m {pip_name} (installation failed)")
                failed.append(pip_name)

        print()

        if failed:
            print(f"\033[31m❌ Failed to install: {', '.join(failed)}\033[0m")
            print()
            print("Try manual installation:")
            print(f"  pip install {' '.join(failed)}")
        else:
            print("\033[32m✓ All packages installed successfully!\033[0m")
            print()
            print("Next steps:")
            print("1. Copy .env.example to .env: cp .env.example .env")
            print("2. Edit .env with your Proxmox host details")
            print("3. Run: python3 proxmox_vmid_manager.py")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nSetup cancelled by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n\033[31m❌ Error: {e}\033[0m")
        sys.exit(1)
