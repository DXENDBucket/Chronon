package research.line;

import net.minecraft.nbt.CompoundTag;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.chunk.ChunkAccess;
import net.minecraft.world.level.chunk.storage.ChunkSerializer;

public final class Cut128 {
    private static Thread owner;
    static int hits,miss,cuts;

    public static boolean inside() {
        return Thread.currentThread()==owner;
    }

    public static CompoundTag encode(ServerLevel level,ChunkAccess chunk) {
        var p=chunk.getPos();
        if (level!=Writes107.world || !Bench49.active || (p.x|p.z)<0 || (p.x|p.z)>3)
            return ChunkSerializer.write(level,chunk);
        if (owner!=null) throw new AssertionError("nested serialization");
        owner=Thread.currentThread();
        Palette124.active=true;
        try {
            var tag=ChunkSerializer.write(level,chunk);
            hits+=Palette124.hits;
            miss+=Palette124.miss;
            cuts++;
            return tag;
        } finally {
            Palette124.reset();
            Palette124.active=false;
            owner=null;
        }
    }
}
