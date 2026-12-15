//! JNI boundary only. The algorithm lives in the safe core crate.
use jni_sys::{JNIEnv, jclass, jint, jobject};
use std::{panic::catch_unwind, slice};

/// # Safety
/// Called by BatchBridge with a JVM-provided JNI environment and a private,
/// writable DirectByteBuffer. No other thread may access it during this call.
/// The borrow ends before returning to Java, even on kernel failure.
#[unsafe(no_mangle)]
pub unsafe extern "system" fn Java_chronon_bridge_BatchBridge_invalidateV1(
    env: *mut JNIEnv,
    _class: jclass,
    buffer: jobject,
    queries: jint,
    used: jint,
) -> jint {
    if env.is_null() || buffer.is_null() || queries < 0 || used < 0 {
        return -1;
    }
    let jni = unsafe { &**env };
    let (Some(capacity), Some(address)) = (jni.GetDirectBufferCapacity, jni.GetDirectBufferAddress)
    else {
        return -1;
    };
    if unsafe { capacity(env, buffer) } < i64::from(used) {
        return -1;
    }
    let ptr = unsafe { address(env, buffer) }.cast::<u8>();
    if ptr.is_null() {
        return -1;
    }
    let run = || {
        let bytes = unsafe { slice::from_raw_parts_mut(ptr, used as usize) };
        chronon_core::invalidate(bytes, queries as usize)
    };
    match catch_unwind(run) {
        Ok(Ok(())) => 0,
        Ok(Err(_)) => -2,
        Err(_) => -3,
    }
}
