//! Paramètres de l'outil, config persistée (thème, dossier d'export).

use serde::{Deserialize, Serialize};
use std::path::PathBuf;

use crate::theme::ThemeChoice;

#[derive(Clone, PartialEq)]
pub struct Params {
    pub mode: String, // "aucun" | "uni" | "ia"
    pub color: [u8; 3],
    pub tol: i32,
    pub erode: i32,
    pub feather: i32,
    pub model: String,
    pub gpu: bool,
    pub crop_mode: String, // "aucun" | "auto" | "manuel"
    pub crop_rect: Option<[i32; 4]>,
    pub trim_tol: i32,
    pub pad: i32,
    pub base: i32,
    pub fit: String, // "ajuster" | "remplir"
}

impl Default for Params {
    fn default() -> Self {
        Params {
            mode: "aucun".into(),
            color: [255, 255, 255],
            tol: 25,
            erode: 1,
            feather: 1,
            model: "ben3".into(),
            gpu: false,
            crop_mode: "auto".into(),
            crop_rect: None,
            trim_tol: 0,
            pad: 0,
            base: 256,
            fit: "ajuster".into(),
        }
    }
}

impl Params {
    pub fn to_json(&self) -> serde_json::Value {
        serde_json::json!({
            "mode": self.mode,
            "color": self.color,
            "tol": self.tol,
            "erode": self.erode,
            "feather": self.feather,
            "model": self.model,
            "gpu": self.gpu,
            "crop": {"mode": self.crop_mode, "rect": self.crop_rect},
            "trim_tol": self.trim_tol,
            "pad": self.pad,
            "base": self.base,
            "fit": self.fit,
        })
    }
}

#[derive(Serialize, Deserialize, Default)]
pub struct Config {
    pub theme: Option<String>,
    pub lang: Option<String>,
    pub dest: Option<String>,
}

pub fn config_path() -> PathBuf {
    let dir = std::env::var("APPDATA")
        .map(PathBuf::from)
        .unwrap_or_else(|_| PathBuf::from("."));
    dir.join("IcoTool").join("config.json")
}

impl Config {
    pub fn load() -> Config {
        std::fs::read_to_string(config_path())
            .ok()
            .and_then(|s| serde_json::from_str(&s).ok())
            .unwrap_or_default()
    }

    pub fn save(&self) {
        if let Ok(dir) = config_path().parent().map(|p| p.to_path_buf()).ok_or(()) {
            let _ = std::fs::create_dir_all(&dir);
            if let Ok(json) = serde_json::to_string_pretty(self) {
                let _ = std::fs::write(config_path(), json);
            }
        }
    }

    pub fn theme(&self) -> Option<ThemeChoice> {
        match self.theme.as_deref() {
            Some("clair") => Some(ThemeChoice::Clair),
            Some("fonce") => Some(ThemeChoice::Fonce),
            _ => None,
        }
    }
}

pub const MODEL_IDS: &[&str] = &["ben3", "birefnet-general", "isnet-general-use", "u2net"];

pub const BASE_SIZES: &[i32] = &[128, 256, 512, 1024];
