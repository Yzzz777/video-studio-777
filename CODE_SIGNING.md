# Code signing policy

**Status: releases are not signed yet.** We plan to apply to the SignPath Foundation program for open source projects. If the project is accepted, this statement will apply to signed releases:

> Free code signing provided by [SignPath.io](https://about.signpath.io), certificate by [SignPath Foundation](https://signpath.org).

Until then, there are two ways to check a file from its [release](https://github.com/Yzzz777/video-studio-777/releases):

- Compare it with the `SHA256SUMS` files.
- Since 0.6.0, every file carries a [build attestation](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations): a signed statement from GitHub that it was built by this repository. It does not replace a Windows certificate, so Windows can still show an "unknown publisher" warning.

```
gh attestation verify Instalador777.exe -R Yzzz777/video-studio-777
```

- Committers and reviewers: [Yzzz777](https://github.com/Yzzz777)
- Approvers: [Yzzz777](https://github.com/Yzzz777)

Release files are built from this repository by [GitHub Actions](https://github.com/Yzzz777/video-studio-777/actions). Every signing request is approved by hand. Changes from other people are reviewed before they are merged. Third-party programs that the installer downloads, such as FFmpeg and Python, are not signed by this project.

This program will not transfer any information to other networked systems unless specifically requested by the user or the person installing or operating it. See the [privacy policy](PRIVACY.md).

To report a problem with a signed file, write to rksagmita@gmail.com.
