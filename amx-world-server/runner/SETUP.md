# Build PC setup (Zohund approves each install)

1. Install Git for Windows and sign in to GitHub with Git Credential Manager (your GitHub login; never pasted into chat).
2. Install Epic's Linux cross-compile toolchain for UE 5.8 (sets LINUX_MULTIARCH_ROOT).
3. Create D:\AMX-Build.
4. In the GitHub repo: Settings > Actions > Runners > New self-hosted runner (Windows). Run the commands GitHub shows, in D:\AMX-Build\runner, with labels: windows, amx-build. The registration token is shown by GitHub only to you.
5. Set repo variable AMX_UPROJECT to the staging copy of the AMX World .uproject (never the production depot).
