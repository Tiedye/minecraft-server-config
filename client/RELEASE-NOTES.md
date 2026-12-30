# Distant Horizons client pack 1.0.0

Prism installation: download the `.mrpack` asset, then **Add Instance > Import**.
Do not import the source-code ZIP. Use Java 25 and start with 4096 MiB maximum
client memory. Add the server address yourself; none is bundled.

Includes Minecraft 26.4.1, Fabric Loader 0.20.1, Fabric API, Distant Horizons
3.5.0, Sodium, FerriteCore and Mod Menu 22.0.0-rc.3 (beta). No shaders, Iris or
Voxy. Enable Distant Generation on both ends for DH streaming. The matching DH
server pin is included in the repository's server manifest.

The build checks exact upstream version metadata, dependency declarations and
JAR size/SHA-1/SHA-512, and produces a checksummed pack with official download
references. No game/mod binaries, server addresses or credentials are included.

**Initial pre-release: not graphical-boot, join or LOD-streaming tested.**
See `client/README.md` and `docs/DISTANT_HORIZONS.md` for setup and rollout.
