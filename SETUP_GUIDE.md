# Quick Setup Guide for Proxmox VMID Manager

## Step 1: Install Dependencies

```bash
pip install requests urllib3 python-dotenv rich
```

Or use requirements.txt:
```bash
pip install -r requirements.txt
```

## Step 2: Create API Tokens (Recommended Method)

For each Proxmox host:

1. Log into Proxmox web interface
2. Navigate to: **Datacenter → Permissions → API Tokens**
3. Click **Add** button
4. Fill in:
   - User: `root@pam` (or your admin user)
   - Token ID: `monitoring` (or any name you prefer)
   - Privilege Separation: **Unchecked** (or create custom role)
   - Expire: Leave blank for no expiration
   - Comment: "VMID Manager Read-Only Access"
5. Click **Add**
6. **IMPORTANT:** Copy the token secret immediately (shown only once!)
7. Format will be: `root@pam!monitoring=xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx`

## Step 3: Configure Environment File

```bash
# Copy example file
cp .env.example .env

# Edit with your details
nano .env
```

Example .env configuration:
```
PVE1_NAME=pve-main
PVE1_URL=https://192.168.1.10:8006
PVE1_TOKEN=root@pam!monitoring=a1b2c3d4-1234-5678-9abc-def012345678

PVE2_NAME=pve-backup
PVE2_URL=https://192.168.1.11:8006
PVE2_TOKEN=root@pam!monitoring=e5f6g7h8-9012-3456-7890-abcdef123456
```

## Step 4: Secure Your Configuration

```bash
# Add .env to .gitignore
echo ".env" >> .gitignore
echo "proxmox_reports/" >> .gitignore

# Set proper permissions
chmod 600 .env
```

## Step 5: Run the Script

```bash
python3 proxmox_vmid_manager.py
```

## Optional: Create Read-Only Role

For better security, create a custom role with minimal permissions:

1. Datacenter → Permissions → Roles → Create
2. Name: `VMIDMonitor`
3. Privileges:
   - VM.Audit
   - Datastore.Audit
   - Sys.Audit
4. Apply role to API token user

## Troubleshooting

### "No Proxmox hosts configured"
- Check .env file exists in same directory as script
- Verify .env file has correct format
- Try running: `cat .env` to verify contents

### "Authentication failed"
- Verify token copied correctly (no spaces or line breaks)
- Check token hasn't expired
- Verify user has necessary permissions

### "Module not found"
- Install missing package: `pip install <package_name>`
- Or reinstall all: `pip install -r requirements.txt`

## What Gets Created

After running, you'll see:
```
./
├── proxmox_vmid_manager.py    # Main script
├── .env                        # Your credentials (git-ignored)
├── .env.example               # Template for GitHub
├── requirements.txt           # Python dependencies
├── README.md                  # Documentation
└── proxmox_reports/          # Generated reports
    ├── proxmox_vmids_20260108_143022.json
    ├── proxmox_vmids_20260108_143022.csv
    └── proxmox_vmids_20260108_143022.md
```

## Next Steps

- Schedule script with cron for regular monitoring
- Use exported CSV for spreadsheet analysis
- Import JSON into dashboards or monitoring tools
- Set up alerts for duplicate VMID detection


## How to change VMID numbers
   # Change Config Files via GUI, e.g. Filezilla or WinSCP
/etc/pve/qemu-server

   # Rename VM LVM Storage Name VIA SSH
cd /dev/pve
lvrename /dev/pve/vm-100-disk-0 /dev/pve/vm-###-disk-0