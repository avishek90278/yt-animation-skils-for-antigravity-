"""Manim Community Edition physics overlay for Earth-Stops-Rotating (9:16 vertical, 30fps).

Run on Kaggle or desktop (NOT Termux):
  manim render --resolution 1080,1920 --fps 30 --transparent \
    studio-3d/manim/terminator_physics.py EquatorialVelocityMath

  manim render --resolution 1080,1920 --fps 30 --transparent \
    studio-3d/manim/terminator_physics.py SixMonthTerminatorDiagram
"""

from manim import (
    BLUE_C,
    DOWN,
    GOLD,
    GREY_B,
    LEFT,
    ORANGE,
    RIGHT,
    UP,
    WHITE,
    Arc,
    Arrow,
    Circle,
    Create,
    FadeIn,
    FadeOut,
    Line,
    MathTex,
    Scene,
    Sector,
    Text,
    VGroup,
    Write,
    config,
)

config.pixel_width = 1080
config.pixel_height = 1920
config.frame_rate = 30
config.frame_width = 9.0
config.frame_height = 16.0


class EquatorialVelocityMath(Scene):
    """Derives equatorial rotational speed v = omega * R (~1,670 km/h) cleanly in 5.4s."""

    def construct(self):
        title = Text("EQUATORIAL SPEED", font_size=46, color=BLUE_C, weight="BOLD").shift(UP * 4.8)
        formula = MathTex(r"v = \omega \cdot R = \frac{2\pi R}{T}", font_size=62, color=WHITE).shift(UP * 2.4)
        earth = Circle(radius=1.7, color=BLUE_C, stroke_width=6).shift(DOWN * 0.2)
        radius = Arrow(earth.get_center(), earth.get_right(), buff=0, color=GOLD, stroke_width=6)
        r_label = MathTex(r"R = 6{,}371\text{ km}", font_size=40, color=GOLD).next_to(radius, DOWN, buff=0.22)
        spin_arc = Arc(radius=2.15, start_angle=0.2, angle=2.1, color=ORANGE, stroke_width=7).shift(DOWN * 0.2)
        result = MathTex(r"v \approx 1{,}670\text{ km/h}", font_size=66, color=ORANGE).shift(DOWN * 3.8)

        self.play(FadeIn(title, shift=UP * 0.2), Create(earth), run_time=0.9)
        self.play(Write(formula), Create(radius), FadeIn(r_label), run_time=1.3)
        self.play(Create(spin_arc), run_time=1.0)
        self.play(Write(result), run_time=1.1)
        self.wait(1.1)


class SixMonthTerminatorDiagram(Scene):
    """Illustrates a tidally locked 6-month day / 6-month night cycle in 8.6s."""

    def construct(self):
        heading = Text("6-MONTH DAY / NIGHT", font_size=44, color=GOLD, weight="BOLD").shift(UP * 5.0)
        orbit = Circle(radius=2.8, color=GREY_B, stroke_width=3).shift(DOWN * 0.2)
        sun = Circle(radius=0.58, color=GOLD, fill_opacity=0.95).shift(DOWN * 0.2)
        sun_lbl = Text("SUN", font_size=26, color=WHITE, weight="BOLD").next_to(sun, DOWN, buff=0.2)

        planet_pos = RIGHT * 2.8 + DOWN * 0.2
        day_half = Sector(radius=0.72, start_angle=3.1416 / 2, angle=3.1416, fill_color=ORANGE, fill_opacity=0.9)
        night_half = Sector(radius=0.72, start_angle=-3.1416 / 2, angle=3.1416, fill_color=BLUE_C, fill_opacity=0.85)
        globe = VGroup(day_half, night_half).move_to(planet_pos)
        term_line = Line(planet_pos + UP * 0.82, planet_pos + DOWN * 0.82, color=WHITE, stroke_width=4)

        day_txt = Text("SCORCHED\n6 MONTHS", font_size=30, color=ORANGE, weight="BOLD").shift(LEFT * 2.1 + DOWN * 4.3)
        night_txt = Text("FROZEN\n6 MONTHS", font_size=30, color=BLUE_C, weight="BOLD").shift(RIGHT * 2.1 + DOWN * 4.3)

        self.play(FadeIn(heading), Create(orbit), FadeIn(sun), FadeIn(sun_lbl), run_time=1.4)
        self.play(FadeIn(globe), Create(term_line), run_time=1.2)
        # Orbit halfway around the Sun while keeping hemisphere orientation fixed in space
        self.play(
            globe.animate.move_to(LEFT * 2.8 + DOWN * 0.2),
            term_line.animate.move_to(LEFT * 2.8 + DOWN * 0.2),
            run_time=3.2,
        )
        self.play(FadeIn(day_txt), FadeIn(night_txt), run_time=1.1)
        self.wait(1.7)
