//! Navigation is independent of the playback clock and decoder.
#[derive(Clone, Copy, Debug)]
pub struct Step {
    pub autoplay: bool,
    pub animated: bool,
}

impl Step {
    fn entry(self) -> Phase {
        if self.autoplay || !self.animated {
            Phase::Playing
        } else {
            Phase::First
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Phase {
    First,
    Playing,
    Held,
}

struct Entry {
    slide: usize,
    step: usize,
    back_to_opening: bool,
    phase: Phase,
}

pub struct StepPlayer {
    entries: Vec<Entry>,
    current: usize,
    phase: Phase,
}

impl StepPlayer {
    /// Enter the first available start. A deck without steps has no player.
    pub fn new(slides: impl IntoIterator<Item = impl IntoIterator<Item = Step>>) -> Option<Self> {
        Self::with_openings(slides.into_iter().map(|steps| (steps, false)))
    }

    /// Each slide supplies its steps and the report's back_to_opening flag.
    pub fn with_openings<S: IntoIterator<Item = Step>>(
        slides: impl IntoIterator<Item = (S, bool)>,
    ) -> Option<Self> {
        // Flatten once so either direction crosses slide boundaries and
        // skips empty slides while preserving the original manifest indices.
        let mut entries = Vec::new();
        for (slide, (steps, back_to_opening)) in slides.into_iter().enumerate() {
            for (step, flags) in steps.into_iter().enumerate() {
                entries.push(Entry {
                    slide,
                    step,
                    phase: flags.entry(),
                    back_to_opening: step == 0 && back_to_opening,
                });
            }
        }
        Some(Self {
            phase: entries.first()?.phase,
            entries,
            current: 0,
        })
    }

    /// Zero-based manifest slide index, step index and playback phase.
    pub fn state(&self) -> (usize, usize, Phase) {
        let entry = &self.entries[self.current];
        (entry.slide, entry.step, self.phase)
    }

    pub fn advance(&mut self) {
        match self.phase {
            Phase::First => self.phase = Phase::Playing,
            Phase::Playing => self.phase = Phase::Held,
            Phase::Held => {
                if let Some(next) = self.entries.get(self.current + 1) {
                    self.current += 1;
                    self.phase = next.phase;
                }
            }
        }
    }

    pub fn clip_ended(&mut self) {
        if self.phase == Phase::Playing {
            self.phase = Phase::Held;
        }
    }

    pub fn back(&mut self) {
        if self.phase != Phase::First && self.entries[self.current].back_to_opening {
            self.phase = Phase::First;
        } else if self.current > 0 {
            self.current -= 1;
            self.phase = Phase::Held;
        }
    }
}

#[cfg(test)]
mod tests {
    use super::{Phase::*, Step, StepPlayer};

    const MANUAL: Step = Step {
        autoplay: false,
        animated: true,
    };
    const AUTO: Step = Step {
        autoplay: true,
        animated: true,
    };

    #[test]
    fn animated_start_shows_first_frame_until_next() {
        let mut p = StepPlayer::new([[MANUAL]]).unwrap();
        p.clip_ended();
        assert_eq!(p.state(), (0, 0, First));
        p.advance();
        assert_eq!(p.state(), (0, 0, Playing));
    }

    #[test]
    fn autoplay_and_unanimated_steps_play_on_entry() {
        let still = Step {
            autoplay: false,
            animated: false,
        };
        let mut p = StepPlayer::new([[AUTO, still]]).unwrap();
        assert_eq!(p.state(), (0, 0, Playing));
        p.clip_ended();
        p.advance();
        assert_eq!(p.state(), (0, 1, Playing));
    }

    #[test]
    fn clip_end_holds_last_frame_until_next_step() {
        let mut p = StepPlayer::new([[AUTO, MANUAL]]).unwrap();
        p.clip_ended();
        assert_eq!(p.state(), (0, 0, Held));
        p.advance();
        assert_eq!(p.state(), (0, 1, First));
    }

    #[test]
    fn next_while_playing_jumps_to_end_then_next_enters_next_slide_start() {
        let mut p = StepPlayer::new([[AUTO], [MANUAL]]).unwrap();
        p.advance();
        assert_eq!(p.state(), (0, 0, Held));
        p.advance();
        assert_eq!(p.state(), (1, 0, First));
    }

    #[test]
    fn back_while_playing_holds_previous_step_even_if_autoplay() {
        let mut p = StepPlayer::new([[AUTO, AUTO]]).unwrap();
        p.clip_ended();
        p.advance();
        p.back();
        assert_eq!(p.state(), (0, 0, Held));
    }

    #[test]
    fn back_from_start_holds_previous_slides_last_step() {
        let mut p = StepPlayer::new([vec![AUTO, AUTO], vec![], vec![MANUAL]]).unwrap();
        for _ in 0..2 {
            p.clip_ended();
            p.advance();
        }
        assert_eq!(p.state(), (2, 0, First));
        p.back();
        assert_eq!(p.state(), (0, 1, Held));
    }

    #[test]
    fn back_shows_opening_once_then_crosses_to_previous_slide() {
        for held in [false, true] {
            let mut p = StepPlayer::with_openings([([AUTO], false), ([AUTO], true)]).unwrap();
            p.clip_ended();
            p.advance();
            if held {
                p.clip_ended();
            }
            p.back();
            p.clip_ended();
            assert_eq!(p.state(), (1, 0, First));
            p.back();
            assert_eq!(p.state(), (0, 0, Held));
            p.back();
            assert_eq!(p.state(), (0, 0, Held));
        }
    }

    #[test]
    fn first_slide_can_replay_its_start_but_later_steps_back_up_normally() {
        let mut p = StepPlayer::with_openings([([AUTO, AUTO], true)]).unwrap();
        p.back();
        p.back();
        assert_eq!(p.state(), (0, 0, First));
        p.advance();
        assert_eq!(p.state(), (0, 0, Playing));
        p.clip_ended();
        p.advance();
        p.back();
        assert_eq!(p.state(), (0, 0, Held));
    }

    #[test]
    fn nothing_before_first_or_after_last() {
        assert!(StepPlayer::new([[]]).is_none());
        let mut p = StepPlayer::new([[AUTO]]).unwrap();
        p.back();
        assert_eq!(p.state(), (0, 0, Playing));
        p.clip_ended();
        p.advance();
        assert_eq!(p.state(), (0, 0, Held));
    }
}
