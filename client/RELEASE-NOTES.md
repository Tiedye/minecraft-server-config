# Distant Horizons client pack 1.0.0

**User-confirmed working deployment:** the server owner reports successful Prism
import and graphical launch, server join, and Distant Horizons LOD streaming with
the matching server configuration deployed. No issues were noticed during that
initial use. This is a report from the deployed setup, not an automated gameplay
test or a guarantee for other hardware, long sessions, or additional mods.

The original `.mrpack`, checksum, version pins, and release tag are unchanged.
This release is no longer a pre-release following that confirmation.

Prism installation: download the `.mrpack` asset, then **Add Instance > Import**.
Do not import the source-code ZIP. Use Java 25 and start with 4096 MiB maximum
client memory. Add the server address yourself; none is bundled.

Includes Minecraft 26.4.1, Fabric Loader 0.20.1, Fabric API, Distant Horizons
3.5.0, Sodium, FerriteCore, Mod Menu 22.0.0-rc.3 (beta), and its Text Placeholder
API dependency. No shaders, Iris or Voxy. Enable Distant Generation on both ends
for DH streaming. The matching DH server pin is included in the repository's
server manifest. Mod Menu's upstream beta classification has not changed.

The build checks exact upstream version metadata, dependency declarations and
JAR size/SHA-1/SHA-512, and produces a checksummed pack with official download
references. No game/mod binaries, server addresses or credentials are included.

See [client setup](https://github.com/Tiedye/minecraft-server-config/blob/main/client/README.md)
and [validation record](https://github.com/Tiedye/minecraft-server-config/blob/main/docs/VALIDATION.md)
for installation, test scope and remaining operational checks.
