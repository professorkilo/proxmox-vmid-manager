#!/usr/bin/env python3
"""
Proxmox VMID Manager - Enhanced Edition
Check VMID existence, find conflicts, and manage VMIDs across multiple non-clustered Proxmox hosts

Features:
- Secure credential management (API tokens or .env file)
- Beautiful console output with Rich library
- Multiple export formats (JSON, CSV, Markdown)
- Find available VMID ranges
- Suggest next available VMIDs
- Migration conflict checker
"""

import os
import sys
import json
import csv
from pathlib import Path
from typing import Dict, List, Tuple, Optional
from datetime import datetime
from collections import defaultdict

try:
    import requests
    import urllib3
    from dotenv import load_dotenv
    from rich.console import Console
    from rich.table import Table
    from rich.panel import Panel
    from rich.progress import Progress, SpinnerColumn, TextColumn
    from rich.prompt import Prompt, Confirm
    from rich import box
    from rich.layout import Layout
    from rich.text import Text
except ImportError as e:
    print(f"Missing required package: {e}")
    print("\nInstall dependencies with:")
    print("pip install requests urllib3 python-dotenv rich")
    sys.exit(1)

# Disable SSL warnings for self-signed certificates
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Initialize Rich console
console = Console()

# Get script directory for output files
SCRIPT_DIR = Path(__file__).parent
OUTPUT_DIR = SCRIPT_DIR / "proxmox_reports"
OUTPUT_DIR.mkdir(exist_ok=True)

# Load environment variables from .env file
load_dotenv(SCRIPT_DIR / ".env")


class ProxmoxConfig:
    """Load Proxmox host configuration from environment variables or .env file"""

    @staticmethod
    def load_hosts() -> List[Dict]:
        """Load host configurations from environment variables"""
        hosts = []
        i = 1

        while True:
            name = os.getenv(f"PVE{i}_NAME")
            url = os.getenv(f"PVE{i}_URL")

            if not name or not url:
                break

            # Support both API tokens and username/password
            api_token = os.getenv(f"PVE{i}_TOKEN")

            if api_token:
                # API token format: user@realm!tokenid=secret
                hosts.append({
                    "name": name,
                    "url": url,
                    "token": api_token,
                    "auth_type": "token"
                })
            else:
                user = os.getenv(f"PVE{i}_USER")
                password = os.getenv(f"PVE{i}_PASSWORD")

                if user and password:
                    hosts.append({
                        "name": name,
                        "url": url,
                        "user": user,
                        "password": password,
                        "auth_type": "password"
                    })

            i += 1

        return hosts


class ProxmoxAPI:
    """Enhanced Proxmox API client with token support"""

    def __init__(self, host_config: Dict):
        self.name = host_config["name"]
        self.url = host_config["url"].rstrip('/')
        self.auth_type = host_config.get("auth_type", "password")

        if self.auth_type == "token":
            self.token = host_config["token"]
            self.ticket = None
            self.csrf_token = None
        else:
            self.username = host_config["user"]
            self.password = host_config["password"]
            self.ticket = None
            self.csrf_token = None

    def authenticate(self) -> bool:
        """Authenticate using API token or username/password"""
        if self.auth_type == "token":
            # API tokens don't need authentication step
            return True

        try:
            response = requests.post(
                f"{self.url}/api2/json/access/ticket",
                data={"username": self.username, "password": self.password},
                verify=False,
                timeout=10
            )
            if response.status_code == 200:
                data = response.json()['data']
                self.ticket = data['ticket']
                self.csrf_token = data['CSRFPreventionToken']
                return True
        except Exception as e:
            console.print(f"[red]Authentication failed for {self.name}: {e}[/red]")

        return False

    def get_headers(self) -> Dict:
        """Get headers for authenticated requests"""
        if self.auth_type == "token":
            return {'Authorization': f'PVEAPIToken={self.token}'}
        else:
            return {
                'CSRFPreventionToken': self.csrf_token,
                'Cookie': f'PVEAuthCookie={self.ticket}'
            }

    def get_nodes(self) -> List[str]:
        """Get list of nodes"""
        try:
            response = requests.get(
                f"{self.url}/api2/json/nodes",
                headers=self.get_headers(),
                verify=False,
                timeout=10
            )
            if response.status_code == 200:
                return [node['node'] for node in response.json()['data']]
        except Exception as e:
            console.print(f"[yellow]Warning: Failed to get nodes from {self.name}: {e}[/yellow]")

        return []

    def get_resources(self, node: str) -> List[Dict]:
        """Get all VMs and containers from a node"""
        resources = []

        # Get VMs (qemu)
        try:
            response = requests.get(
                f"{self.url}/api2/json/nodes/{node}/qemu",
                headers=self.get_headers(),
                verify=False,
                timeout=10
            )
            if response.status_code == 200:
                for vm in response.json()['data']:
                    resources.append({
                        'vmid': vm['vmid'],
                        'name': vm.get('name', 'N/A'),
                        'type': 'VM',
                        'status': vm.get('status', 'unknown'),
                        'tags': vm.get('tags', ''),
                        'node': node,
                        'host': self.name,
                        'cpu': vm.get('cpus', 0),
                        'mem': vm.get('maxmem', 0),
                        'disk': vm.get('maxdisk', 0)
                    })
        except Exception as e:
            console.print(f"[yellow]Warning: Failed to get VMs from {node}: {e}[/yellow]")

        # Get Containers (lxc)
        try:
            response = requests.get(
                f"{self.url}/api2/json/nodes/{node}/lxc",
                headers=self.get_headers(),
                verify=False,
                timeout=10
            )
            if response.status_code == 200:
                for ct in response.json()['data']:
                    resources.append({
                        'vmid': ct['vmid'],
                        'name': ct.get('name', 'N/A'),
                        'type': 'LXC',
                        'status': ct.get('status', 'unknown'),
                        'tags': ct.get('tags', ''),
                        'node': node,
                        'host': self.name,
                        'cpu': ct.get('cpus', 0),
                        'mem': ct.get('maxmem', 0),
                        'disk': ct.get('maxdisk', 0)
                    })
        except Exception as e:
            console.print(f"[yellow]Warning: Failed to get containers from {node}: {e}[/yellow]")

        return resources


class VMIDManager:
    """Manage and analyze VMIDs across multiple hosts"""

    def __init__(self):
        self.all_resources = {}
        self.vmid_index = defaultdict(list)

    def collect_all(self, hosts: List[Dict]) -> None:
        """Collect VMIDs from all configured hosts"""

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console
        ) as progress:

            for host_config in hosts:
                task = progress.add_task(
                    f"[cyan]Connecting to {host_config['name']}...", 
                    total=None
                )

                api = ProxmoxAPI(host_config)

                if not api.authenticate():
                    progress.update(task, description=f"[red]✗ {host_config['name']} - Auth failed")
                    continue

                nodes = api.get_nodes()
                if not nodes:
                    progress.update(task, description=f"[red]✗ {host_config['name']} - No nodes")
                    continue

                host_resources = []
                for node in nodes:
                    resources = api.get_resources(node)
                    host_resources.extend(resources)

                self.all_resources[host_config['name']] = host_resources

                # Build VMID index
                for resource in host_resources:
                    self.vmid_index[resource['vmid']].append({
                        'host': host_config['name'],
                        'resource': resource
                    })

                progress.update(
                    task, 
                    description=f"[green]✓ {host_config['name']} - Found {len(host_resources)} resources"
                )

    def get_duplicates(self) -> Dict[int, List]:
        """Find VMIDs that exist on multiple hosts"""
        return {vmid: locations for vmid, locations in self.vmid_index.items() 
                if len(locations) > 1}

    def find_available_ranges(self, min_range: int = 5) -> List[Tuple[int, int]]:
        """Find available VMID ranges"""
        used_vmids = sorted(self.vmid_index.keys())

        if not used_vmids:
            return [(100, 999999)]

        ranges = []
        start = 100

        for vmid in used_vmids:
            if vmid - start >= min_range:
                ranges.append((start, vmid - 1))
            start = vmid + 1

        # Add range after last VMID
        if 999999 - start >= min_range:
            ranges.append((start, 999999))

        return ranges

    def suggest_next_vmid(self, preferred_range: Optional[Tuple[int, int]] = None) -> int:
        """Suggest next available VMID"""
        if preferred_range:
            start, end = preferred_range
            for vmid in range(start, end + 1):
                if vmid not in self.vmid_index:
                    return vmid

        # Default: find first available from 100
        vmid = 100
        while vmid in self.vmid_index:
            vmid += 1
        return vmid

    def check_migration_conflicts(self, vmid: int, target_host: str) -> Optional[Dict]:
        """Check if VMID would conflict on target host"""
        if vmid not in self.vmid_index:
            return None

        for location in self.vmid_index[vmid]:
            if location['host'] == target_host:
                return location['resource']

        return None

    def get_statistics(self) -> Dict:
        """Get overall statistics"""
        total_vms = sum(1 for resources in self.all_resources.values() 
                       for r in resources if r['type'] == 'VM')
        total_lxcs = sum(1 for resources in self.all_resources.values() 
                        for r in resources if r['type'] == 'LXC')

        return {
            'total_hosts': len(self.all_resources),
            'total_resources': len(self.vmid_index),
            'total_vms': total_vms,
            'total_lxcs': total_lxcs,
            'duplicates': len(self.get_duplicates()),
            'vmid_range_used': (min(self.vmid_index.keys()), max(self.vmid_index.keys())) 
                              if self.vmid_index else (0, 0)
        }


class ReportGenerator:
    """Generate various reports and exports"""

    def __init__(self, manager: VMIDManager):
        self.manager = manager
        self.timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    def print_header(self) -> None:
        """Print fancy header"""
        console.print(Panel.fit(
            "[bold cyan]Proxmox VMID Manager[/bold cyan]\n"
            "[dim]Multi-Host VMID Checker & Analyzer[/dim]",
            border_style="cyan",
            box=box.DOUBLE
        ))

    def print_statistics(self) -> None:
        """Print overall statistics"""
        stats = self.manager.get_statistics()

        table = Table(title="📊 Overview Statistics", box=box.ROUNDED, show_header=False)
        table.add_column("Metric", style="cyan")
        table.add_column("Value", style="green bold", justify="right")

        table.add_row("Total Hosts", str(stats['total_hosts']))
        table.add_row("Total Resources", str(stats['total_resources']))
        table.add_row("Virtual Machines", str(stats['total_vms']))
        table.add_row("LXC Containers", str(stats['total_lxcs']))
        table.add_row("Duplicate VMIDs", str(stats['duplicates']))

        if stats['vmid_range_used'][0] > 0:
            table.add_row("VMID Range Used", 
                         f"{stats['vmid_range_used'][0]} - {stats['vmid_range_used'][1]}")

        console.print(table)
        console.print()

    def print_host_summary(self) -> None:
        """Print resources by host"""
        table = Table(
            title="🖥️  Resources by Host", 
            box=box.ROUNDED,
            show_lines=True
        )

        table.add_column("VMID", style="yellow", justify="right")
        table.add_column("Type", style="cyan")
        table.add_column("Name", style="white")
        table.add_column("Status", style="green")
        table.add_column("Tags", style="magenta")
        table.add_column("Host", style="blue")
        table.add_column("Node", style="dim")

        all_resources_flat = []
        for host_name, resources in self.manager.all_resources.items():
            all_resources_flat.extend(resources)

        # Sort by VMID
        for resource in sorted(all_resources_flat, key=lambda x: x['vmid']):
            status_style = "green" if resource['status'] == "running" else "yellow"
            table.add_row(
                str(resource['vmid']),
                resource['type'],
                resource['name'][:30],
                f"[{status_style}]{resource['status']}[/{status_style}]",
                resource['tags'][:20] if resource['tags'] else "",
                resource['host'],
                resource['node']
            )

        console.print(table)
        console.print()

    def print_duplicates(self) -> None:
        """Print duplicate VMIDs"""
        duplicates = self.manager.get_duplicates()

        if not duplicates:
            console.print(Panel(
                "[green]✓ No duplicate VMIDs found across hosts[/green]",
                border_style="green"
            ))
            return

        console.print(Panel(
            f"[yellow]⚠ Found {len(duplicates)} duplicate VMID(s)[/yellow]",
            border_style="yellow"
        ))

        for vmid, locations in sorted(duplicates.items()):
            table = Table(
                title=f"VMID {vmid} - {len(locations)} locations",
                box=box.SIMPLE,
                show_header=True
            )
            table.add_column("Host", style="cyan")
            table.add_column("Name", style="white")
            table.add_column("Type", style="yellow")
            table.add_column("Status", style="green")

            for loc in locations:
                r = loc['resource']
                table.add_row(loc['host'], r['name'], r['type'], r['status'])

            console.print(table)

        console.print()

    def print_available_ranges(self) -> None:
        """Print available VMID ranges"""
        ranges = self.manager.find_available_ranges(min_range=10)

        table = Table(title="🔍 Available VMID Ranges (10+ free)", box=box.ROUNDED)
        table.add_column("Start", style="green", justify="right")
        table.add_column("End", style="green", justify="right")
        table.add_column("Count", style="cyan", justify="right")

        for start, end in ranges[:10]:  # Show top 10
            count = end - start + 1
            table.add_row(str(start), str(end), f"{count:,}")

        console.print(table)
        console.print()

        # Suggest next VMID
        next_vmid = self.manager.suggest_next_vmid()
        console.print(f"[green]💡 Suggested next VMID: {next_vmid}[/green]\n")

    def export_json(self) -> str:
        """Export to JSON"""
        filename = OUTPUT_DIR / f"proxmox_vmids_{self.timestamp}.json"

        export_data = {
            'timestamp': datetime.now().isoformat(),
            'statistics': self.manager.get_statistics(),
            'hosts': self.manager.all_resources,
            'duplicates': {str(k): v for k, v in self.manager.get_duplicates().items()}
        }

        with open(filename, 'w') as f:
            json.dump(export_data, f, indent=2)

        return str(filename)

    def export_csv(self) -> str:
        """Export to CSV"""
        filename = OUTPUT_DIR / f"proxmox_vmids_{self.timestamp}.csv"

        with open(filename, 'w', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(['VMID', 'Name', 'Type', 'Status', 'Tags', 'Host', 'Node', 'CPU', 'Memory_MB', 'Disk_GB'])

            for host_name, resources in self.manager.all_resources.items():
                for r in sorted(resources, key=lambda x: x['vmid']):
                    writer.writerow([
                        r['vmid'],
                        r['name'],
                        r['type'],
                        r['status'],
                        r['tags'],
                        r['host'],
                        r['node'],
                        r['cpu'],
                        r['mem'] // (1024**2) if r['mem'] > 0 else 0,
                        r['disk'] // (1024**3) if r['disk'] > 0 else 0
                    ])

        return str(filename)

    def export_markdown(self) -> str:
        """Export to Markdown"""
        filename = OUTPUT_DIR / f"proxmox_vmids_{self.timestamp}.md"

        with open(filename, 'w') as f:
            f.write(f"# Proxmox VMID Report\n\n")
            f.write(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")

            # Statistics
            stats = self.manager.get_statistics()
            f.write("## Statistics\n\n")
            f.write(f"- Total Hosts: {stats['total_hosts']}\n")
            f.write(f"- Total Resources: {stats['total_resources']}\n")
            f.write(f"- VMs: {stats['total_vms']} | LXCs: {stats['total_lxcs']}\n")
            f.write(f"- Duplicate VMIDs: {stats['duplicates']}\n\n")

            # Resources by host
            f.write("## Resources by Host\n\n")
            for host_name, resources in self.manager.all_resources.items():
                f.write(f"### {host_name}\n\n")
                f.write("| VMID | Type | Name | Status | Tags |\n")
                f.write("|------|------|------|--------|------|\n")

                for r in sorted(resources, key=lambda x: x['vmid']):
                    f.write(f"| {r['vmid']} | {r['type']} | {r['name']} | {r['status']} | {r['tags']} |\n")

                f.write("\n")

        return str(filename)


def main():
    """Main application"""

    # Load configuration
    hosts = ProxmoxConfig.load_hosts()

    if not hosts:
        console.print(Panel(
            "[red]No Proxmox hosts configured![/red]\n\n"
            "Create a .env file or set environment variables.\n"
            "See .env.example for format.",
            title="Configuration Error",
            border_style="red"
        ))
        return

    # Create manager and collect data
    manager = VMIDManager()
    report = ReportGenerator(manager)

    report.print_header()
    console.print(f"[dim]Checking {len(hosts)} Proxmox host(s)...[/dim]\n")

    manager.collect_all(hosts)

    if not manager.all_resources:
        console.print("[red]No data collected. Check your configuration and connectivity.[/red]")
        return

    console.print()

    # Display reports
    report.print_statistics()
    report.print_duplicates()
    report.print_available_ranges()

    # Ask for detailed view
    if Confirm.ask("Show detailed resource list?", default=False):
        console.print()
        report.print_host_summary()

    # Export options
    console.print(Panel("[cyan]Export Options[/cyan]", border_style="cyan"))

    exports = []
    if Confirm.ask("Export to JSON?", default=True):
        exports.append(('JSON', report.export_json()))

    if Confirm.ask("Export to CSV?", default=True):
        exports.append(('CSV', report.export_csv()))

    if Confirm.ask("Export to Markdown?", default=False):
        exports.append(('Markdown', report.export_markdown()))

    if exports:
        console.print("\n[green]✓ Exported successfully:[/green]")
        for format_name, filepath in exports:
            console.print(f"  • {format_name}: [cyan]{filepath}[/cyan]")

    console.print(f"\n[dim]All reports saved to: {OUTPUT_DIR}[/dim]")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        console.print("\n[yellow]Interrupted by user[/yellow]")
    except Exception as e:
        console.print(f"\n[red]Error: {e}[/red]")
        import traceback
        console.print(f"[dim]{traceback.format_exc()}[/dim]")
