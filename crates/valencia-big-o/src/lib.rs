//! Core of the Valencia daylight Big-O project: the data, the film clock and the scenes as plain data.
//!
//! * [`solar_ephemeris`]: NOAA solar calculation and the 2027 records.
//! * [`complexity_bench`]: five algorithms with operation counters.
//! * [`timeline`], [`layout`] and [`scenes`]: what each frame of the film shows, without drawing it.
//! * [`report`]: text tables and byte-stable JSON for the command line and the video.

#[cfg(not(target_arch = "wasm32"))]
pub mod browser;
#[cfg(not(target_arch = "wasm32"))]
pub mod capture;
pub mod complexity_bench;
pub mod controls;
pub mod layout;
#[cfg(target_arch = "wasm32")]
pub mod page;
pub mod report;
pub mod scenes;
pub mod solar_ephemeris;
pub mod timeline;
#[cfg(target_arch = "wasm32")]
pub mod webgl_scene;
