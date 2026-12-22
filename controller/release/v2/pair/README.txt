Internal V2 pairing for a fresh or upgraded guest with writable USB.
Use a trusted FAT32 stick and trusted Mac. Keep physical control of it.
Use a private directory on the Mac for these tools. Verify the kit ZIP
before extraction. Use Python 3.11+ with AsyncSSH 2.24.2 as tested.
Reserve both IPv4 addresses in DHCP. Use one device at a time.

1. Substitute a new device name, mounted USB path, Mac IP and board IP.

    python3 pair.py prepare den /Volumes/STICK 192.168.1.10 192.168.1.12

Eject the stick from macOS. Only the public keys go on the stick.
2. In the board shell run

    usb mount rw
    sha256sum /mnt/usb/LILPAIR/PAIR.SH

Compare with the Mac hash before running the script. Stop on any difference.
This grants that Mac root access while ssh-start runs on the board.

    sh /mnt/usb/LILPAIR/PAIR.SH
    usb eject

Record the first 16 hexadecimal characters of the reply hash. Save with F12.
3. On the Mac use the actual code displayed by the board.

    python3 pair.py finish den /Volumes/STICK CODE
    python3 pair.py share den

Open Network Files on the board. Each device has its own Mac folder
under ~/.local/share/lil-linux/v2/NAME/files. Ctrl+C stops sharing.
For SSH use the following on the Mac, then run ssh-start on the board.

    python3 pair.py relay den

From a second Mac terminal run

    python3 pair.py connect den

Ctrl+C at the board stops SSH. Keep both private key directories private.
The device keys are in /usr/tl59/lil/pair. No automatic service starts.
An existing pairing is never replaced. To resume after losing the stick
use python3 pair.py export den /Volumes/STICK on another trusted stick
and repeat step 2. Use the same kit version and Mac key folder.
