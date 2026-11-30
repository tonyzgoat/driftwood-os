See [../docs/testing.md](../docs/testing.md).

- `boot-test.sh`: live boot on BIOS, UEFI and the Hatchbox preset (QMP screendump check)
- `install-test.sh`: scripted install to qcow2, then boot the installed disk
- `measure.sh`: RAM, boot time and disk numbers for docs/benchmarks.md
- `winapps-test.sh`: install and launch the compatibility-list apps (run inside Driftwood)
- `lib/`: QMP client, screenshot analysis, shared helpers
