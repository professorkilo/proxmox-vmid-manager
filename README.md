# Proxmox VMID Manager
Authored by github.com/professorkilo

Python tool for managing VMIDs across multiple non-clustered Proxmox hosts; great for pre-migration steps.
Tested and works across versions of PVE, PBS, PDM.

## Features

✨ **Security First**
- API token authentication (recommended)
- Environment variable support via .env file
- No hardcoded passwords in scripts

🎨 **Beautiful Interface**
- Rich terminal UI with colors and tables
- Progress indicators for host scanning
- Interactive prompts

📊 **Comprehensive Analysis**
- Detect duplicate VMIDs across hosts
- Find available VMID ranges
- Suggest next available VMIDs
- Check migration conflicts
- Overall statistics and reporting

📁 **Multiple Export Formats**
- JSON (full data export)
- CSV (spreadsheet-ready)
- Markdown (documentation-friendly)

⚡ **Always Up-to-Date**
- Automated dependency management
- Latest stable versions from PyPI
- Version compatibility checking

## Latest Package Versions

As of January 8, 2026:
- **requests**: 2.32.5 (Aug 2025)
- **urllib3**: 2.6.3 (Jan 2026) - Just released with security fixes!
- **python-dotenv**: 1.2.1 (Oct 2025)
- **rich**: 14.2.0 (Oct 2025)

## Installation

### Quick Start (Automated - Recommended)

```bash
python3 setup.py
```

The setup script will:
- Check your Python version (3.7+ required)
- Connect to PyPI to find latest package versions
- Show which packages are installed vs. available
- Offer to install/update packages automatically

### Manual Installation Options

**Option 1: Install with minimum versions** (recommended for production)
```bash
pip install -r requirements.txt
```
Uses `>=` constraints to ensure you get at least the tested versions but allows newer compatible releases.

**Option 2: Individual packages**
```bash
pip install requests urllib3 python-dotenv rich
```

## Configuration

1. **Create your configuration file:**
   ```bash
   cp .env.example .env
   nano .env  # or use your preferred editor
   ```

2. **Create API tokens in Proxmox (recommended):**
   - In Proxmox web UI: **Datacenter → Permissions → API Tokens → Add**
   - Create a token for each host (e.g., "monitoring")
   - Grant necessary permissions (PVMAdmin or custom role with VM.Audit)
   - Copy the token secret (shown only once!)
   - Add to .env file in format: `root@pam!tokenid=secret`

3. **Example .env file:**
   ```bash
   PVE1_NAME=pve-main
   PVE1_URL=https://192.168.1.10:8006
   PVE1_TOKEN=root@pam!monitoring=a1b2c3d4-xxxx-xxxx-xxxx-xxxxxxxxxxxx

   PVE2_NAME=pve-backup
   PVE2_URL=https://192.168.1.11:8006
   PVE2_TOKEN=root@pam!monitoring=e5f6g7h8-xxxx-xxxx-xxxx-xxxxxxxxxxxx
   ```

## Usage

```bash
python3 proxmox_vmid_manager.py
```

The script will:
1. Connect to all configured hosts
2. Collect all VMIDs (VMs and LXCs)
3. Display statistics and duplicate warnings
4. Show available VMID ranges
5. Offer to export reports

### Interactive Features

- Choose to display detailed resource listings
- Select which export formats you want (JSON, CSV, Markdown)
- All reports saved to `./proxmox_reports/` directory

## Output Files

All reports are timestamped and saved to `./proxmox_reports/`:
- `proxmox_vmids_YYYYMMDD_HHMMSS.json` - Full data export
- `proxmox_vmids_YYYYMMDD_HHMMSS.csv` - Spreadsheet format
- `proxmox_vmids_YYYYMMDD_HHMMSS.md` - Markdown report

## Security Notes

⚠️ **Important for GitHub:**
- Always add `.env` to your `.gitignore`
- Use API tokens instead of passwords
- Never commit credentials to version control
- Use `PVEAuditor` role for read-only access if you only need monitoring

### API Token Permissions

Minimum required permissions for monitoring:
- `VM.Audit` - View VM information
- `Datastore.Audit` - View storage information
- `Sys.Audit` - View system information

Create a custom role or use the built-in `PVEAuditor` role for read-only access.

## Advanced Usage

### Check specific VMID availability

```python
vmid = 1234
conflict = manager.check_migration_conflicts(vmid, "pve-host2")
if conflict:
    print(f"VMID {vmid} already exists on pve-host2: {conflict['name']}")
else:
    print(f"VMID {vmid} is available on pve-host2")
```

### Find VMID in specific range

```python
# Find next available VMID in production range (2000-2999)
next_vmid = manager.suggest_next_vmid(preferred_range=(2000, 2999))
print(f"Next available production VMID: {next_vmid}")
```

### Export programmatically

```python
# Export all formats without prompts
json_file = report.export_json()
csv_file = report.export_csv()
md_file = report.export_markdown()
```

## Troubleshooting

### "No module named 'dotenv'"
The package is called `python-dotenv`, not just `dotenv`:
```bash
pip install python-dotenv
```

### Authentication fails
- Verify API token is correct and not expired
- Check firewall allows port 8006/8007
- Ensure user/token has sufficient permissions
- Test token in Proxmox web UI first

### SSL certificate errors
- SSL verification is disabled by default for self-signed certs
- Consider using proper SSL certificates in production

### No hosts found
- Check `.env` file exists in same directory as script
- Verify `.env` file format (see `.env.example`)
- Try: `cat .env` to verify contents

### Version conflicts
Run the setup script to check compatibility:
```bash
python3 setup.py
```

## Updating Dependencies

To update all packages to latest versions:
```bash
pip install --upgrade -r requirements.txt
```

Or use the setup script:
```bash
python3 setup.py
# Choose option 1 to install/update to latest
```

## Project Structure

```
proxmox-vmid-manager/
├── proxmox_vmid_manager.py    # Main application
├── setup.py                   # Automated dependency installer
├── requirements.txt           # Minimum version constraints (>=)
├── .env                       # Your credentials (git-ignored)
├── .env.example              # Template for GitHub
├── README.md                 # This file
├── SETUP_GUIDE.md           # Detailed setup instructions
└── proxmox_reports/         # Generated reports (auto-created)
    ├── proxmox_vmids_*.json
    ├── proxmox_vmids_*.csv
    └── proxmox_vmids_*.md
```

## Scheduling Automatic Reports

Add to crontab for daily reports at 2 AM:
```bash
0 2 * * * cd /path/to/proxmox-vmid-manager && /usr/bin/python3 proxmox_vmid_manager.py
```

## Contributing

Feel free to submit issues and enhancement requests!

## Changelog

### v2.0 - January 2026
- ✨ Enhanced setup script with automatic PyPI version checking
- 📦 Updated to latest package versions (urllib3 2.6.3, rich 14.2.0)
- 🎯 Multiple requirements files for different use cases
- 🔒 Improved security documentation
- 📝 Better error handling and troubleshooting guides

### v1.0 - January 2026
- 🎉 Initial release
- 🔐 API token authentication
- 🎨 Rich terminal UI
- 📊 Multi-format exports
- 🔍 Duplicate detection and conflict checking
