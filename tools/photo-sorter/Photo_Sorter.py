# Photo Sorter -- version 3.3

import os
import sys
import shutil
import json
import string
import time
import tkinter as tk
from tkinter import filedialog, ttk, messagebox
from datetime import datetime

# In a PyInstaller --onefile build, __file__ points to a temporary folder that is
# deleted on exit, so keep config.json next to the .exe instead.
if getattr(sys, "frozen", False):
    SCRIPT_DIR = os.path.dirname(os.path.abspath(sys.executable))
else:
    SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(SCRIPT_DIR, "config.json")

# --auto: launched by the Windows Task Scheduler when a disk is connected.
# Stay silent when there is nothing to do (no DCIM folder, no new photos).
AUTO_MODE = "--auto" in sys.argv
AUTO_WAIT_SECONDS = 20  # time given to Windows to mount the card

def select_directory(title_text: str) -> str:
    """Opens a GUI dialog to select a directory."""
    folder_path = filedialog.askdirectory(title=title_text)
    if not folder_path:
        print(f"Operation canceled: No directory selected for '{title_text}'.")
        sys.exit(0)
    return folder_path

def load_or_create_config() -> dict:
    """Loads config, ensuring backwards compatibility and saving defaults if missing."""
    default_config = {
        "destination_dir": "",
        "valid_extensions": [".jpeg", ".jpg", ".png", ".raw", ".cr2", ".cr3", ".dng"]
    }
    
    config = default_config.copy()
    config_needs_saving = False
    
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r") as f:
                saved_config = json.load(f)
                
            # Check for valid destination directory
            if "destination_dir" in saved_config and os.path.exists(saved_config["destination_dir"]):
                config["destination_dir"] = saved_config["destination_dir"]
            else:
                config_needs_saving = True
                
            # Check for extensions list
            if "valid_extensions" in saved_config:
                # Sanitize loaded extensions (ensure they start with '.' and are lowercase)
                config["valid_extensions"] = [
                    ext.lower() if ext.startswith('.') else f".{ext.lower()}" 
                    for ext in saved_config["valid_extensions"]
                ]
            else:
                config_needs_saving = True
                
        except json.JSONDecodeError:
            print("Config file corrupted. Regenerating defaults.")
            config_needs_saving = True
    else:
        config_needs_saving = True
        
    # If destination is still missing, prompt the user via GUI
    if not config["destination_dir"]:
        config["destination_dir"] = select_directory("Select Destination Directory (Where to save sorted photos)")
        config_needs_saving = True
        
    # Save the updated config back to the file if anything was missing/updated
    if config_needs_saving:
        with open(CONFIG_FILE, "w") as f:
            json.dump(config, f, indent=4)
            print("Configuration file updated/created.")
            
    return config

def find_dcim_drive() -> str:
    """Scans all available Windows drive letters for a DCIM folder."""
    available_drives = [f"{d}:\\" for d in string.ascii_uppercase if os.path.exists(f"{d}:\\")]
    
    for drive in available_drives:
        dcim_path = os.path.join(drive, "DCIM")
        if os.path.exists(dcim_path) and os.path.isdir(dcim_path):
            return dcim_path
            
    return ""

def wait_for_dcim_drive(timeout: float) -> str:
    """Retries find_dcim_drive() until a DCIM folder appears or the timeout expires."""
    deadline = time.monotonic() + timeout
    while True:
        dcim = find_dcim_drive()
        if dcim or time.monotonic() >= deadline:
            return dcim
        time.sleep(1)

def get_file_date(file_path: str) -> str:
    """Gets the file's modification time and formats it as yyyy.mm.dd."""
    timestamp = os.path.getmtime(file_path)
    date_obj = datetime.fromtimestamp(timestamp)
    return date_obj.strftime('%Y.%m.%d')

def run_process(root, source_dir, dest_dir, valid_extensions, progress_bar, status_label):
    error_log = []
    
    # PHASE 1: SCANNING
    status_label.config(text="Scanning... [0]")
    root.update()
    
    scanned_files = []
    scan_count = 0
    
    for r, dirs, files in os.walk(source_dir):
        for filename in files:
            ext = os.path.splitext(filename)[1].lower()
            if ext in valid_extensions:
                file_path = os.path.join(r, filename)
                scanned_files.append((filename, file_path))
                scan_count += 1
                
                # Update UI periodically to keep it responsive without slowing down the scan
                if scan_count % 15 == 0:
                    status_label.config(text=f"Scanning... [{scan_count}]")
                    root.update()
                    
    status_label.config(text=f"Scanning... [{scan_count}]")
    root.update()
    
    # PHASE 2: CREATING FOLDERS
    files_to_transfer = []
    skipped_count = 0
    
    for filename, file_path in scanned_files:
        try:
            folder_name = get_file_date(file_path)
            status_label.config(text=f"Creating folders... [{folder_name}]")
            root.update()
            
            target_folder = os.path.join(dest_dir, folder_name)
            # Create folder if it doesn't exist (exist_ok prevents errors if it does)
            os.makedirs(target_folder, exist_ok=True)
                
            target_path = os.path.join(target_folder, filename)
            
            # Check if file already exists to skip it
            if os.path.exists(target_path):
                skipped_count += 1
            else:
                files_to_transfer.append((file_path, target_path, filename))
                
        except Exception as e:
            error_log.append(f"Error preparing '{filename}': {e}")
            
    # PHASE 3: TRANSFERRING
    total_to_transfer = len(files_to_transfer)

    # Automatic run with nothing new on the card: close without bothering the user
    if AUTO_MODE and total_to_transfer == 0 and not error_log:
        root.destroy()
        return
    progress_bar['maximum'] = total_to_transfer if total_to_transfer > 0 else 1
    progress_bar['value'] = 0
    
    transferred_count = 0
    
    if total_to_transfer > 0:
        for i, (src, dst, filename) in enumerate(files_to_transfer):
            try:
                shutil.move(src, dst)
                transferred_count += 1
            except Exception as e:
                error_log.append(f"Error transferring '{filename}': {e}")
                
            progress_bar['value'] = i + 1
            status_label.config(text=f"Transferring... [{i + 1} / {total_to_transfer}]")
            root.update()
    else:
        progress_bar['value'] = 1
        status_label.config(text="Transferring... [0 / 0]")
        root.update()
        
    # FINISH & REPORT
    summary_msg = (
        f"Sorting complete!\n\n"
        f"Photos transferred: {transferred_count}\n"
        f"Photos skipped (already exist): {skipped_count}\n"
        f"Errors encountered: {len(error_log)}"
    )
    
    if error_log:
        summary_msg += "\n\nError Log:\n" + "\n".join(error_log[:10])
        if len(error_log) > 10:
            summary_msg += f"\n... and {len(error_log) - 10} more errors."
        messagebox.showwarning("Process Complete with Errors", summary_msg)
    else:
        messagebox.showinfo("Process Complete", summary_msg)
        
    # Open the destination folder in Windows File Explorer
    try:
        os.startfile(dest_dir)
    except Exception as e:
        print(f"Could not open destination directory: {e}")
        
    root.destroy()

def main():
    # Initialize main Tkinter window but hide it for initial dialogs
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    
    if AUTO_MODE:
        source_dir = wait_for_dcim_drive(AUTO_WAIT_SECONDS)
        if not source_dir:
            # Not a camera card (USB stick, disk removal...): exit silently
            root.destroy()
            sys.exit(0)
    else:
        source_dir = find_dcim_drive()
        if not source_dir:
            messagebox.showerror("Error", "No DCIM folder found on any connected drive.")
            sys.exit(0)
        
    # Load configuration (Destination directory & Valid extensions)
    config = load_or_create_config()
    dest_dir = config["destination_dir"]
    valid_extensions = set(config["valid_extensions"])  # Convert to set for faster lookups
    
    # Configure and reveal the Progress UI
    root.deiconify()
    root.title("Photo Sorter")
    
    # Set window size and center it on screen
    window_width = 400
    window_height = 120
    screen_width = root.winfo_screenwidth()
    screen_height = root.winfo_screenheight()
    center_x = int(screen_width / 2 - window_width / 2)
    center_y = int(screen_height / 2 - window_height / 2)
    root.geometry(f'{window_width}x{window_height}+{center_x}+{center_y}')
    root.resizable(False, False)
    
    # UI Layout matching Windows style
    header_label = ttk.Label(root, text="Photo Sorter", font=("Segoe UI", 10, "bold"))
    header_label.pack(anchor="w", padx=15, pady=(10, 0))
    
    progress_bar = ttk.Progressbar(root, orient="horizontal", length=370, mode="determinate")
    progress_bar.pack(padx=15, pady=(10, 5))
    
    status_label = ttk.Label(root, text="Starting...", font=("Segoe UI", 9))
    status_label.pack(anchor="w", padx=15, pady=(0, 10))
    
    # Start the process with a slight delay so the UI can render first
    root.after(500, lambda: run_process(root, source_dir, dest_dir, valid_extensions, progress_bar, status_label))
    
    root.mainloop()

if __name__ == "__main__":
    main()

# CHANGELOG
# Version 1.0: Initial release. Added GUI directory selection, photo file filtering, and date-based sorting (yyyy.mm.dd).
# Version 2.0: Major refactor for automation. Added automatic A-Z drive scanning for DCIM folder. Implemented config.json to save the destination directory persistently to bypass GUI on automated runs. Replaced os.listdir with os.walk to properly scan camera subfolders. Ensured working directory independence.
# Version 3.0: GUI overhaul. Implemented a native Windows-style Progressbar UI using tkinter.ttk. Separated logic into 3 visual phases (Scanning, Creating folders, Transferring). Progress bar only increments during the transfer phase. Added detailed end-of-process error logging and messagebox summaries. Handled folder/file duplication skipping gracefully.
# Version 3.1: Added functionality to automatically open the destination folder in Windows File Explorer after closing the completion messagebox using os.startfile.
# Version 3.2: Migrated valid file extensions to config.json. The script now dynamically reads extensions and will automatically append default extensions (.jpeg, .jpg, .png, .raw, .cr2, .cr3, .dng) to existing config files if missing.
# Version 3.3: Added --auto mode for the Windows Task Scheduler (launched when a disk is connected). Waits up to 20 s for the card to mount, and exits silently when no DCIM folder is found or there are no new photos to transfer.
