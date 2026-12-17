//! JNI measurements in a disposable Windows x64 server. Only touch the calling thread.
use std::ffi::c_void;

#[link(name = "kernel32")]
extern "system" {
    fn GetCurrentThread() -> *mut c_void;
    fn GetCurrentProcessorNumber() -> u32;
    fn QueryThreadCycleTime(thread: *mut c_void, cycles: *mut u64) -> i32;
    fn SetThreadAffinityMask(thread: *mut c_void, mask: usize) -> usize;
}

#[no_mangle]
pub extern "system" fn Java_research_line_Cpu53_processor(_: *mut c_void, _: *mut c_void) -> i32 {
    unsafe { GetCurrentProcessorNumber() as i32 }
}

#[no_mangle]
pub extern "system" fn Java_research_line_Cpu53_cycles(_: *mut c_void, _: *mut c_void) -> i64 {
    let mut cycles = 0;
    if unsafe { QueryThreadCycleTime(GetCurrentThread(), &mut cycles) } == 0 {
        return -1;
    }
    cycles as i64
}

#[no_mangle]
pub extern "system" fn Java_research_line_Cpu53_affinity(
    _: *mut c_void,
    _: *mut c_void,
    mask: i64,
) -> i64 {
    if mask <= 0 {
        return 0;
    }
    unsafe { SetThreadAffinityMask(GetCurrentThread(), mask as usize) as i64 }
}
