use std::collections::VecDeque;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(crate) enum Job {
    Load(usize, Option<usize>),
    Frame(usize, usize),
    Clips(usize),
}

pub(crate) struct Queue(VecDeque<Job>);

impl Queue {
    pub fn new(slides: usize) -> Self {
        Self((0..slides).map(|i| Job::Load(i, None)).collect())
    }

    pub fn expand(&mut self, slide: usize, steps: usize) {
        // A promoted load jumps the queue only for the visible frame.
        // Leave the remaining jobs in deck order.
        let at = self.0.partition_point(|job| match job {
            Job::Load(i, _) | Job::Frame(i, _) | Job::Clips(i) => *i < slide,
        });
        self.0.insert(at, Job::Clips(slide));
        for step in (0..steps).rev() {
            self.0.insert(at, Job::Frame(slide, step));
        }
    }

    pub fn prioritize(&mut self, slide: usize, step: usize) -> bool {
        let visible = Job::Frame(slide, step);
        let Some(index) = self
            .0
            .iter()
            .position(|job| *job == visible || matches!(job, Job::Load(i, _) if *i == slide))
        else {
            return false;
        };
        let next = match self.0.remove(index) {
            Some(Job::Load(..)) => Job::Load(slide, Some(step)),
            _ => visible,
        };
        self.0.push_front(next);
        true
    }

    pub fn pop(&mut self) -> Option<Job> {
        self.0.pop_front()
    }
}

#[cfg(test)]
mod tests {
    use super::{Job::*, Queue};

    #[test]
    fn only_the_visible_frame_jumps_deck_order() {
        let mut jobs = Queue::new(2);
        assert!(jobs.prioritize(1, 1));
        assert_eq!(jobs.pop(), Some(Load(1, Some(1))));
        jobs.expand(1, 2);
        assert!(jobs.prioritize(1, 1));
        assert_eq!(jobs.pop(), Some(Frame(1, 1)));
        assert_eq!(jobs.pop(), Some(Load(0, None)));
    }

    #[test]
    fn changing_visibility_jumps_pending_frames_and_clips_once() {
        let mut jobs = Queue::new(2);
        assert!(jobs.prioritize(1, 1));
        assert_eq!(jobs.pop(), Some(Load(1, Some(1))));
        jobs.expand(1, 2);
        assert!(!jobs.prioritize(1, 2));
        assert!(jobs.prioritize(1, 1));
        assert_eq!(jobs.pop(), Some(Frame(1, 1)));
        assert!(!jobs.prioritize(1, 1));
        assert!(jobs.prioritize(0, 0));
        assert_eq!(jobs.pop(), Some(Load(0, Some(0))));
        jobs.expand(0, 1);
        assert!(jobs.prioritize(0, 0));
        assert!(jobs.prioritize(0, 0));
        for expected in [Frame(0, 0), Clips(0), Frame(1, 0), Clips(1)] {
            assert_eq!(jobs.pop(), Some(expected));
        }
        assert_eq!(jobs.pop(), None);
    }
}
