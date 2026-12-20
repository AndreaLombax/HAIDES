# Vendored: xterm.js, its fit addon and its WebGL addon

Taken on 2026-11-12 from the npm registry's tarballs with `curl`; no Node, no bundler, no CDN. The ES modules are
used as the tarballs ship them. Phase 1b copies these same files to `ade/web/vendor/` and carries this record with
them; a copy whose checksum differs from the one below is not the reviewed one.

| package | version | licence | tarball | registry `dist.shasum` (sha1) | registry `dist.integrity` |
|---|---|---|---|---|---|
| `@xterm/xterm` | 6.0.0 | MIT | `https://registry.npmjs.org/@xterm/xterm/-/xterm-6.0.0.tgz` | `93637b0f2ee3a70718b5746a27c9c506af16745b` | `sha512-TQwDdQGtwwDt+2cgKDLn0IRaSxYu1tSUjgKarSDkUM0ZNiSRXFpjxEsvc/Zgc5kq5omJ+V0a8/kIM2WD3sMOYg==` |
| `@xterm/addon-fit` | 0.11.0 | MIT | `https://registry.npmjs.org/@xterm/addon-fit/-/addon-fit-0.11.0.tgz` | `ba4778b69fcc9044a060c2176bbe077657d7b37e` | `sha512-jYcgT6xtVYhnhgxh3QgYDnnNMYTcf8ElbxxFzX0IZo+vabQqSPAjC3c1wJrKB5E19VwQei89QCiZZP86DCPF7g==` |
| `@xterm/addon-webgl` | 0.19.0 | MIT | `https://registry.npmjs.org/@xterm/addon-webgl/-/addon-webgl-0.19.0.tgz` | `02533c3f7c0af3ac9a44bbb095cbd47d48e90c25` | `sha512-b3fMOsyLVuCeNJWxolACEUED0vm7qC0cy4wRvf3oURSzDTYVQiGPhTnhWZwIHdvC48Y+oLhvYXnY4XDXPoJo6A==` |

Both downloaded tarballs matched the registry's sha1 and sha512 above. sha256 of each tarball:
`908e66e04af6c8dc6b00dd3b54de088e2e81e5ed866284fd6c2fb3c2d1c7a3f6` (xterm-6.0.0.tgz),
`26003b4517a132b64e4ff228fd88a5fda3fff5e606c76093f6dcff772e9ecec0` (addon-fit-0.11.0.tgz).

The WebGL addon was added on 2026-11-26 (the correction round of «controls and menus», chosen on a measure): published
on 2025-12-22 in the same minute as `@xterm/xterm` 6.0.0, no peer dependency declared, no `import` of its own. Its
tarball matched the registry's sha1 and sha512 above when it was downloaded and again before its files were kept;
sha256 `b51c9ca08dfd1b35e1f1b833334497a9a8412110569b26e03cb6e1ab7341fb61` (addon-webgl-0.19.0.tgz). `js/gpu` loads it.

## Files kept, with their sha256

| file here | from the tarball | sha256 |
|---|---|---|
| `xterm.mjs` | `package/lib/xterm.mjs` | `b336ec65a086c056d4804b3d4c2347da5663d3f23c3f25be866467bd8857ad59` |
| `xterm.css` | `package/css/xterm.css` | `854a7c0fb70e8b1a083c16797ab827299fb18744f5ad34f227b48337e33293c6` |
| `addon-fit.mjs` | `package/lib/addon-fit.mjs` | `2d87e1bddc73be9111de8beee5370c3bb7aac9c94e18e6f245f02ca741ef1769` |
| `LICENSE-xterm` | `package/LICENSE` of `@xterm/xterm` | `b569f629d00f2626a8100df2a1798210535621e42164dfd426a6fe5aac7b0ccd` |
| `LICENSE-addon-fit` | `package/LICENSE` of `@xterm/addon-fit` | `e256f01188af527e4d06d21d06fbf785ae9c50d4b328bf03cbe0ba7f0aa4228f` |
| `addon-webgl.mjs` | `package/lib/addon-webgl.mjs` | `5ac2cbbb8a861ba99176eda0ee91f10c08de32d091e3488edf699ad111131ebb` |
| `LICENSE-addon-webgl` | `package/LICENSE` of `@xterm/addon-webgl` | `21b975c39532001d431dc3b2c29fbff691d83f370833a66b54698bda290fde0e` |

The source maps the modules name in their last line are not kept; a browser asking for them gets a 404.

Check: `sha256sum ade/web/vendor/xterm.mjs ade/web/vendor/xterm.css ade/web/vendor/addon-fit.mjs
ade/web/vendor/addon-webgl.mjs`, or `tests/unit/test_vendor.py`, which holds the same digests.

Copied here from the spike's `vendor/` folder (Phase 0; removed at stage 5, last present in commit `61cc1bf`) on 2026-11-12
(stage 1 of the build), byte for byte.
