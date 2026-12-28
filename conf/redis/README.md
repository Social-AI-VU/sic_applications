# Redis

`redis.conf` has the settings, for all systems.

The other files are Redis 8.12.2 for Windows. They come unchanged from the msys2 build of
[redis-windows](https://github.com/redis-windows/redis-windows/releases/tag/8.12.2)
(SHA256 of the zip file: `885bbe7c561448d65b7330a74b173a215a9003ef6299eaf765d6e0f9f775c16a`).
On macOS and Linux you install Redis yourself.

These files have their own licenses:

| File | Part of | License |
| --- | --- | --- |
| `redis-server.exe` | [Redis](https://github.com/redis/redis/tree/8.12.2) | RSALv2, SSPLv1 or AGPLv3, see `LICENSE-redis.txt` |
| `msys-2.0.dll` | [MSYS2 runtime](https://github.com/msys2/msys2-runtime) | LGPLv3 or later, with a linking exception |
| `msys-crypto-4.dll`, `msys-ssl-4.dll` | [OpenSSL](https://github.com/openssl/openssl) | Apache-2.0 |
| `msys-stdc++-6.dll`, `msys-gcc_s-seh-1.dll` | [GCC](https://gcc.gnu.org/) | GPLv3 with the GCC Runtime Library Exception |
