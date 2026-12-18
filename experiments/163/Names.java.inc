// This audit owns these two writes only while it calls the serializer. Both are undone
    // in the same stack frame. The saved list must outlive the temporary names.
    public interface TestName { void chronon$name(net.minecraft.network.chat.Component name); }
    private static final Set<BlockPos> changed=new HashSet<>();
    private static boolean unknown;
    static int different,exceptionCount,fallback;

    private static void cut(ServerLevel level) {
        boolean distinct=step==16 || step==504 || step==512 || step==528;
        unknown=step==512;
        check(changed.isEmpty() && out[0].getCustomName()==null && out[35].getCustomName()==null,"prior name");
        try {
            if (distinct) {
                ((TestName)(Object)out[0]).chronon$name(net.minecraft.network.chat.Component.literal("First"));
                ((TestName)(Object)out[35]).chronon$name(net.minecraft.network.chat.Component.literal("Second"));
                if (!unknown) {
                    changed.add(out[0].getBlockPos());
                    changed.add(out[35].getBlockPos());
                }
            }
            var tag=Cut128.encode(level,level.getChunk(0,0));
            check((tag.get("block_entities") instanceof Frozen)!=unknown,"route");
            snapshots.put("k"+step,tag.get("block_entities"));
            probes++;
        } finally {
            if (distinct) {
                ((TestName)(Object)out[0]).chronon$name(null);
                ((TestName)(Object)out[35]).chronon$name(null);
            }
            changed.clear();
            unknown=false;
        }
    }
