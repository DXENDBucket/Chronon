//! One synchronous write phase followed by reads of every fixed sensor.
//! All coordinates are inclusive cell indices in a 32 x 32 grid.
#![forbid(unsafe_code)]

#[derive(Debug, PartialEq)]
pub enum Error {
    Layout,
    Rectangle,
}

fn row_span(rect: &[u8]) -> Result<(std::ops::RangeInclusive<usize>, u32), Error> {
    let (x0, x1, z0, z1) = (rect[0], rect[1], rect[2], rect[3]);
    if x0 > x1 || x1 >= 32 || z0 > z1 || z1 >= 32 {
        return Err(Error::Rectangle);
    }
    let mask = (u32::MAX << x0) & (u32::MAX >> (31 - x1));
    Ok((usize::from(z0)..=usize::from(z1), mask))
}

/// Layout v1: 4*q sensor bytes, q output flags, 4*m change bytes.
/// On failure discard the whole result. No data is retained between calls.
pub fn invalidate(data: &mut [u8], q: usize) -> Result<(), Error> {
    let header = q.checked_mul(5).ok_or(Error::Layout)?;
    if data.len() < header || !(data.len() - header).is_multiple_of(4) {
        return Err(Error::Layout);
    }
    let (head, writes) = data.split_at_mut(header);
    let (sensors, output) = head.split_at_mut(q * 4);
    let mut dirty = [0u32; 32];
    for rect in writes.as_chunks::<4>().0 {
        let (span, mask) = row_span(rect)?;
        for z in span {
            dirty[z] |= mask;
        }
    }
    for (slot, rect) in output.iter_mut().zip(sensors.as_chunks::<4>().0) {
        let (mut span, mask) = row_span(rect)?;
        *slot = u8::from(span.any(|z| dirty[z] & mask != 0));
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn full_width_last_bit_and_reset() {
        let mut frame = [0, 31, 31, 31, 0, 30, 31, 31, 9, 9, 31, 31, 31, 31];
        invalidate(&mut frame, 2).unwrap();
        assert_eq!(&frame[8..10], &[1, 0]);
        invalidate(&mut frame[..10], 2).unwrap();
        assert_eq!(&frame[8..10], &[0, 0]);
        invalidate(&mut [], 0).unwrap();
    }

    #[test]
    fn invalid_inputs() {
        assert_eq!(invalidate(&mut [0; 3], 1), Err(Error::Layout));
        assert_eq!(invalidate(&mut [], usize::MAX), Err(Error::Layout));
        assert_eq!(invalidate(&mut [0; 6], 1), Err(Error::Layout));
        assert_eq!(invalidate(&mut [0, 32, 0, 0], 0), Err(Error::Rectangle));
        assert_eq!(invalidate(&mut [3, 2, 0, 0, 0], 1), Err(Error::Rectangle));
    }
}
