{ pkgs ? import <nixpkgs> {} }:

pkgs.mkShell {
  buildInputs = [
    pkgs.python312
    pkgs.python312Packages.pillow
    pkgs.python312Packages.numpy
    pkgs.python312Packages.imageio
    pkgs.python312Packages.imageio-ffmpeg
    pkgs.python312Packages.av
  ];
}
