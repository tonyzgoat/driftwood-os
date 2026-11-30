# Build container for Driftwood OS. live-build needs to mount proc/sys and
# create device nodes inside its chroot, so the container must be privileged:
#
#   docker build -t driftwood-build .
#   docker run --rm --privileged -v "$PWD":/src -v driftwood-cache:/build driftwood-build
#
# The ISO lands in ./out/. The named volume keeps live-build's package cache
# between runs, so rebuilds don't download everything again.
FROM debian:trixie

RUN apt-get update \
 && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
      live-build debootstrap apt-utils xorriso squashfs-tools isolinux syslinux-common \
      grub-pc-bin grub-efi-amd64-bin mtools dosfstools \
      python3 librsvg2-bin ca-certificates curl gpg \
 && rm -rf /var/lib/apt/lists/*

ENV DRIFTWOOD_BUILD_DIR=/build
WORKDIR /src
CMD ["bash", "./build.sh"]
