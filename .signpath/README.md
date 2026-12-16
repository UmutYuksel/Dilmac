# Code signing

Windows releases are to be signed through [SignPath Foundation](https://signpath.org)'s free program for open source
projects, so Windows' SmartScreen no longer warns before the setup runs. Until the project is accepted the release
workflow builds unsigned, as before: every signing step is skipped while the repository variable
`SIGNPATH_ORGANIZATION_ID` is not set.

## Once accepted

1. In SignPath, the project (slug `dilmac`) gets two artifact configurations from this folder:
   [`exe.xml`](artifact-configurations/exe.xml) with the slug `exe` and
   [`setup.xml`](artifact-configurations/setup.xml) with the slug `setup`. Both check that the file's product name is
   `Dilmaç` and its product version the release's version (`pc/build_exe.py` and `installer/dilmac.iss` set both).
2. Link the predefined "GitHub.com" trusted build system to the project.
3. In the GitHub repository (Settings → Secrets and variables → Actions):
   - secret `SIGNPATH_API_TOKEN`: the API token of a SignPath user who may submit signing requests;
   - variable `SIGNPATH_ORGANIZATION_ID`: the organization's id;
   - only if SignPath named them differently: variables `SIGNPATH_PROJECT_SLUG` (default `dilmac`) and
     `SIGNPATH_POLICY_SLUG` (default `release-signing`).

## A release

`.github/workflows/release.yml` builds `Dilmac.exe`, sends it for signing, builds the setup around the signed exe,
sends the setup, and only then writes `latest.json`, so the updater's SHA-256 values are those of the signed files.
SignPath Foundation wants every signing request approved by hand: each release waits (up to an hour per file) for the
two approvals on signpath.io. If one is not given in time the release fails and nothing is published; run the workflow
again from the Actions tab.

Not yet tried with SignPath: Inno Setup pads the setup's version strings with spaces ("Dilmaç" and then spaces, the
same after the version). If SignPath turns the setup down for its product name or version, that padding is the first
thing to look at (SignPath's documentation does not say whether it trims the values).

The signing policy, roles and privacy statement are in the README's
[Code signing policy](../README.md#code-signing-policy) section.
