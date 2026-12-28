use zed_extension_api::{self as zed, Result};
use std::path::{Path, PathBuf};

const VERSION: &str = env!("CARGO_PKG_VERSION");
struct KovaExtension;
fn python(wt: &zed::Worktree) -> Option<String> {
    match zed::current_platform().0 {
        zed::Os::Windows => wt.which("python").or_else(|| wt.which("python3")),
        _ => wt.which("python3").or_else(|| wt.which("python")),
    }
}
fn absolute(path: &Path) -> Result<String> {
    let path = if path.is_absolute() { path.to_path_buf() } else {
        std::env::current_dir().map_err(|e| e.to_string())?.join(path)
    };
    Ok(path.to_string_lossy().to_string())
}
fn scripts() -> Result<PathBuf> {
    let dir = PathBuf::from(format!("server-{VERSION}"));
    std::fs::create_dir_all(&dir).map_err(|e| e.to_string())?;
    for (name, data) in [
        ("kon_lsp.py", include_str!("../server/kon_lsp.py")),
        ("kova_proxy.py", include_str!("../server/kova_proxy.py")),
    ] {
        std::fs::write(dir.join(name), data).map_err(|e| e.to_string())?;
    }
    Ok(dir)
}
fn platform() -> Result<(&'static str, &'static str, &'static str)> {
    let (os, arch) = zed::current_platform();
    let arch = match arch {
        zed::Architecture::Aarch64 => "arm64",
        zed::Architecture::X8664 => "x86_64",
        _ => return Err("Kova supports 64-bit platforms".to_string()),
    };
    Ok(match os {
        zed::Os::Windows => ("windows",arch,".exe"),
        zed::Os::Linux => ("linux",arch,""),
        zed::Os::Mac => ("macos",arch,""),
    })
}
fn download_kova(id: &zed::LanguageServerId) -> Result<String> {
    let (os,arch,suffix) = platform()?;
    let base = format!("kova-{os}-{arch}");
    let dir = PathBuf::from(format!("kova-{VERSION}-{os}-{arch}"));
    let binary = format!("kova{suffix}");
    let direct = dir.join(&binary);
    let nested = dir.join(&base).join(&binary);
    if !direct.is_file() && !nested.is_file() {
        zed::set_language_server_installation_status(id, &zed::LanguageServerInstallationStatus::Downloading);
        let (ext,kind) = if os=="windows" {("zip",zed::DownloadedFileType::Zip)} else {("tar.gz",zed::DownloadedFileType::GzipTar)};
        zed::download_file(&format!("https://github.com/kovalang-org/kova/releases/download/v{VERSION}/{base}.{ext}"),dir.to_str().unwrap(),kind)?;
    }
    let file = if direct.is_file(){direct}else{nested};
    if !file.is_file() { return Err("Kova archive did not contain the expected executable".to_string()); }
    if suffix.is_empty(){zed::make_file_executable(file.to_str().unwrap())?;}
    absolute(&file)
}
fn download_kon(id: &zed::LanguageServerId) -> Result<String> {
    let (os,arch,suffix)=platform()?;
    let file=PathBuf::from(format!("kon-{VERSION}-{os}-{arch}{suffix}"));
    if !file.is_file() {
        zed::set_language_server_installation_status(id,&zed::LanguageServerInstallationStatus::Downloading);
        zed::download_file(&format!("https://github.com/KUZNEC-ENGINE/kova-zed/releases/download/v{VERSION}/kon-{os}-{arch}{suffix}"),file.to_str().unwrap(),zed::DownloadedFileType::Uncompressed)?;
    }
    if suffix.is_empty(){zed::make_file_executable(file.to_str().unwrap())?;}
    absolute(&file)
}
impl zed::Extension for KovaExtension {
    fn new() -> Self { Self }
    fn language_server_command(&mut self, id: &zed::LanguageServerId, worktree: &zed::Worktree) -> Result<zed::Command> {
        let settings = zed::settings::LspSettings::for_worktree(id.as_ref(), worktree)?;
        let mut env = worktree.shell_env();
        let mut args = vec!["lsp".to_string()];
        let mut path = settings.settings.as_ref().and_then(|v| v.get(if id.as_ref() == "kon-lsp" {"parser_path"} else {"compiler_path"})).and_then(|v| v.as_str()).map(str::to_string);
        if let Some(binary) = settings.binary {
            if binary.path.is_some() {path = binary.path;}
            if let Some(extra) = binary.arguments { args = extra; }
            if let Some(extra) = binary.env { env.extend(extra); }
        }
        let resolve = |p: String| -> Result<String> {
            if p.contains('/')||p.contains('\\') { Ok(p) }
            else { worktree.which(&p).ok_or_else(|| format!("{p} is not available in PATH")) }
        };
        if id.as_ref() == "kon-lsp" {
            let interpreter=python(worktree).ok_or_else(||"KON LSP needs Python 3.10+ in PATH".to_string())?;
            let parser=match path {Some(p)=>resolve(p)?,None=>match worktree.which("kon"){Some(p)=>p,None=>download_kon(id)?}};
            return Ok(zed::Command {command:interpreter,args:vec![absolute(&scripts()?.join("kon_lsp.py"))?,"--parser".into(),parser],env});
        }
        // Explicit path retains the user's compiler and build environment. Otherwise use the pinned release.
        let command = match path { Some(p)=>resolve(p)?,None=>download_kova(id)? };
        // Python is optional for the built-in server. If available, use the standard-LSP supplement.
        if let Some(interpreter)=python(worktree) {
            let mut proxy_args=vec![absolute(&scripts()?.join("kova_proxy.py"))?,command];
            proxy_args.extend(args);
            return Ok(zed::Command{command:interpreter,args:proxy_args,env});
        }
        Ok(zed::Command{command,args,env})
    }
    fn language_server_initialization_options(&mut self, id: &zed::LanguageServerId, wt: &zed::Worktree) -> Result<Option<zed::serde_json::Value>> {
        Ok(zed::settings::LspSettings::for_worktree(id.as_ref(), wt)?.initialization_options)
    }
    fn language_server_workspace_configuration(&mut self, id: &zed::LanguageServerId, wt: &zed::Worktree) -> Result<Option<zed::serde_json::Value>> {
        Ok(zed::settings::LspSettings::for_worktree(id.as_ref(), wt)?.settings)
    }
}
zed::register_extension!(KovaExtension);

