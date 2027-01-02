//! The pictures as plain data: solids, a camera and text. No graphics here, so
//! every rule about size, margins and scale is tested without a graphics card.

use glam::{Mat4, Vec2, Vec3};

/// The page that all pixel sizes refer to.
pub const WIDTH: f32 = 1920.0;
pub const HEIGHT: f32 = 1080.0;
pub const MARGIN_X: f32 = 96.0;
pub const MARGIN_Y: f32 = 54.0;

pub type Color = [u8; 3];
pub const RED: Color = [0xe4, 0x47, 0x2b];
pub const BLUE: Color = [0x1f, 0x6f, 0xb2];
pub const AMBER: Color = [0xf0, 0xa6, 0x3c];
pub const SAND: Color = [0xe6, 0xd6, 0xbf];
pub const WHITE: Color = [0xff, 0xff, 0xff];
pub const DARK: Color = [0x22, 0x30, 0x2f];

/// A box standing at `base`, the middle of its lower face.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Solid {
    pub base: Vec3,
    pub size: Vec3,
    pub color: Color,
    /// Whether the left and right faces are drawn.
    pub sides: bool,
    /// How much the solid rises for each unit to the right of its middle.
    pub slope: f32,
}

impl Solid {
    pub fn new(base: Vec3, size: Vec3, color: Color) -> Self {
        Self {
            base,
            size,
            color,
            sides: true,
            slope: 0.0,
        }
    }

    /// A solid on the ground with its front face at `front`.
    pub fn standing(x: f32, front: f32, size: Vec3, color: Color) -> Self {
        Self::new(Vec3::new(x, 0.0, front - size.z / 2.0), size, color)
    }

    pub fn corners(&self) -> [Vec3; 8] {
        std::array::from_fn(|i| {
            let side = |bit: usize| if i >> bit & 1 == 1 { 0.5 } else { -0.5 };
            let corner = self.size * Vec3::new(side(0), side(1) + 0.5, side(2));
            self.base + corner + Vec3::Y * self.slope * corner.x
        })
    }
}

/// A camera: where it stands, where it looks, and its vertical angle in degrees.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct View {
    pub eye: Vec3,
    pub target: Vec3,
    pub angle: f32,
}

impl View {
    pub fn matrix(&self) -> Mat4 {
        Mat4::perspective_rh_gl(self.angle.to_radians(), WIDTH / HEIGHT, 1.0, 200.0)
            * Mat4::look_at_rh(self.eye, self.target, Vec3::Y)
    }

    /// Pixel of a point on the page, from the top left.
    pub fn project(&self, point: Vec3) -> Vec2 {
        let p = self.matrix().project_point3(point);
        Vec2::new((p.x + 1.0) / 2.0 * WIDTH, (1.0 - p.y) / 2.0 * HEIGHT)
    }

    /// Left, top, right and bottom of a solid on the page, in pixels.
    pub fn bounds(&self, solid: &Solid) -> [f32; 4] {
        let points = solid.corners().map(|corner| self.project(corner));
        let low = points.into_iter().fold(points[0], Vec2::min);
        let high = points.into_iter().fold(points[0], Vec2::max);
        [low.x, low.y, high.x, high.y]
    }
}

/// Which point of a text stands at its `x`.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Align {
    Left,
    Middle,
    Right,
}

/// Upright text on the page.
#[derive(Clone, Debug, PartialEq)]
pub struct Label {
    pub text: String,
    /// Height of the letters' em square in pixels.
    pub px: f32,
    pub x: f32,
    /// Vertical middle.
    pub y: f32,
    pub align: Align,
    pub color: Color,
    /// Whether it is code, in letters of equal width.
    pub mono: bool,
}

impl Label {
    pub fn new(text: impl Into<String>, px: f32, x: f32, y: f32, align: Align) -> Self {
        Self {
            text: text.into(),
            px,
            x,
            y,
            align,
            color: DARK,
            mono: false,
        }
    }

    /// A line of code, from the left.
    pub fn code(line: &str, px: f32, x: f32, y: f32) -> Self {
        Self {
            mono: true,
            ..Self::new(line, px, x, y, Align::Left)
        }
    }

    /// Width with room to spare: no letter of the bold font is wider than this.
    pub fn width(&self) -> f32 {
        if self.mono {
            return 0.6 * self.px * self.text.chars().count() as f32;
        }
        let em: f32 = self
            .text
            .chars()
            .map(|c| match c {
                'm' | 'w' | 'M' | 'W' => 0.96,
                'A'..='Z' => 0.76,
                ' ' | ',' | '.' | ':' | 'i' | 'l' => 0.34,
                'f' | 'r' | 't' => 0.42,
                _ => 0.66,
            })
            .sum();
        self.px * em
    }

    /// Left, top, right and bottom in pixels.
    pub fn bounds(&self) -> [f32; 4] {
        let left = match self.align {
            Align::Left => self.x,
            Align::Middle => self.x - self.width() / 2.0,
            Align::Right => self.x - self.width(),
        };
        let half = self.px * 0.6;
        [left, self.y - half, left + self.width(), self.y + half]
    }
}

/// Everything needed to draw one frame.
#[derive(Clone, Debug, PartialEq)]
pub struct Scene {
    pub view: View,
    pub solids: Vec<Solid>,
    pub labels: Vec<Label>,
}

/// `4,999,950,000`.
pub fn grouped(number: u64) -> String {
    let digits = number.to_string();
    let mut out = String::new();
    for (i, digit) in digits.chars().enumerate() {
        if i > 0 && (digits.len() - i).is_multiple_of(3) {
            out.push(',');
        }
        out.push(digit);
    }
    out
}

/// How many times `small` goes into `large`: one digit after the point below 10.
pub fn times(large: u64, small: u64) -> String {
    let ratio = large as f64 / small as f64;
    if ratio < 10.0 {
        format!("{ratio:.1}")
    } else {
        grouped(ratio.round() as u64)
    }
}

/// `9 h 23 min`, to the nearest minute.
pub fn hours_and_minutes(secs: f64) -> String {
    let minutes = (secs / 60.0).round() as u64;
    format!("{} h {} min", minutes / 60, minutes % 60)
}

/// `3 min 27 s`, to the nearest second.
pub fn minutes_and_seconds(secs: f64) -> String {
    let secs = secs.round() as u64;
    format!("{} min {} s", secs / 60, secs % 60)
}
