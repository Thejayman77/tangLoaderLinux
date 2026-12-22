# Dropbear on tangUX

The first trial checks the client from Unit 1 to a restricted test peer on
the development Mac. It does not start a login service on either machine.
Use on the trusted development LAN only. The initial HTTP download includes
the expected hash and host public key, so it does not establish independent
trust in the Mac over an untrusted network.

## Build and run

From the repository root, use the same RV32 musl compiler as Tang Files.
The build pins [Dropbear 2026.95](https://matt.ucc.asn.au/dropbear/releases/)
to the SHA-256 from the upstream SHA256SUM.asc file.

    bash userland/ssh/build.sh
    uv venv --no-project .work/ssh/host --python "$(command -v python3)"
    uv pip install --python .work/ssh/host/bin/python asyncssh==2.24.2
    .work/ssh/host/bin/python -u userland/ssh/serve.py

Run the printed command on the physical Linux console. The dot sources
the script so ssh is available through PATH in this shell after a pass.
The temporary HOME and known_hosts apply only inside the check. The
normal HOME, login scripts and existing key files are left alone.

The helper serves only Unit 1 on TCP 8049 and accepts SSH on TCP 2228.
It generates a temporary server key in memory. The board generates its
own key under a private directory in /tmp. Only the public half goes to
the helper. Successful authentication permits a fixed reply to a per-run
challenge. There is no Mac shell or arbitrary command execution. Ctrl+C
stops the helper. The board files disappear on reboot.

## Scope

The 319 KiB static binary provides ssh/dbclient, dropbearkey and dropbear.
Host and user keys are Ed25519. There is no zlib, agent forwarding, SFTP
subsystem or password login to the Tang server. Client password login
is available for normal outbound connections. The test needs no password.

## Mac to Unit 1

On December 16 Unit 1 passed both the client check and a remote command
from the Mac. The board reported Linux riscv32, UID 0 and 376 KiB available
during the remote command. See evidence/ssh/return.log.
The return connection uses an outbound SSH tunnel because the S3 translates
outbound traffic and has no inbound SSH mapping. Start the second helper
on the Mac from the repository root.

    .work/ssh/host/bin/python -u userland/ssh/pair.py

Run the printed wget command in the same Tang shell that passed the client
trial. It needs LIL_SSH from that trial. Fetch a fresh script each time
because the pairing token is single-use. Use only on a trusted LAN. The
bootstrap script runs as root and obtains the Mac public keys over HTTP.

Leave the Tang command running. After the Mac reports the loopback request,
run the printed ssh command on that Mac. This grants root on the Tang.
The helper serves Unit 1 on port 8050 and accepts its SSH tunnel on 2229.
The only allowed listener is 127.0.0.1 port 2227 on the Mac, forwarding
to 127.0.0.1 port 2222 on the Tang. No Mac shell is provided. Each helper
run has its own private directory and SSH config under .work/ssh. Each
Tang launch uses a new host key and a separate temporary authorized_keys
directory on /dev (devtmpfs). The CP41 image has UID 501 on /root,
which fails Dropbear’s ownership check. Neither machine's regular SSH files are modified.

Ctrl+C on the Tang closes the tunnel and stops the board listener.
Ctrl+C on the Mac helper removes its temporary config and key on normal
shutdown. Neither service starts at boot.
