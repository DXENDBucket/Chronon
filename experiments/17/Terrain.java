package research.deadlines;

import java.io.*;
import java.nio.file.*;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.chunk.*;

public final class Terrain {
    static final int SIDE = 8;
    static final int ROWS = 11;
    static Object single(PalettedContainer<?> p) {
        Object first = p.get(0, 0, 0);
        return p.maybeHas(v -> v != first) ? null : first;
    }

    public static ChunkAccess[][] load(ServerLevel level) throws IOException {
        if (level.getSeed() != 1002026L) throw new AssertionError("seed");
        var chunks = new ChunkAccess[ROWS][SIDE];
        var log = new StringBuilder("x,z,multi,classified,biomes,mask,biome_mask,hash,actual_biomes,biome_hash\n");
        for (int row=0; row<ROWS; row++) for (int col=0; col<SIDE; col++) {
            int x=col + switch(row) {case 8 -> 32; case 9 -> -64; case 10 -> 96; default -> 0;};
            int z=switch(row) {case 8 -> 32; case 9 -> 64; case 10 -> -96; default -> row;};
            var chunk = level.getChunk(x,z);
            chunks[row][col] = chunk;
            if (chunk.getSections().length != 24) throw new AssertionError("height");
            int mask=0, estimated=0, biomes=0;
            long hash=1, biomeHash=1;
            int actual=0;
            for (int j=0; j<24; j++) {
                var section=chunk.getSections()[j];
                var p=section.getStates();
                boolean multi=single(p)==null;
                if (multi) estimated++;
                if (single((PalettedContainer<?>)section.getBiomes())==null) biomes |= 1<<j;
                var b=section.getBiomes();
                for (int i=0; i<64; i++) {
                    var biome=b.get(i&3,i>>>4,(i>>>2)&3);
                    if (biome!=b.get(0,0,0)) actual |= 1<<j;
                    biomeHash=31*biomeHash+biome.unwrapKey().orElseThrow().location().hashCode();
                }
                var first=p.get(0,0,0);
                for (int i=0; i<4096; i++) {
                    var state=p.get(i&15,i>>>8,(i>>>4)&15);
                    if (state!=first) mask |= 1<<j;
                    hash=31*hash+net.minecraft.world.level.block.Block.getId(state);
                }
                if (!multi && (mask & (1<<j))!=0) throw new AssertionError("false single block");
            }
            int n=Integer.bitCount(mask);
            if (estimated<n || (actual & ~biomes)!=0) throw new AssertionError("false single");
            log.append(x+","+z+","+n+","+estimated+","+Integer.bitCount(biomes)+","+mask+","+biomes+","+hash+
                       ","+Integer.bitCount(actual)+","+biomeHash+"\n");
        }
        Files.writeString(Path.of("terrain.csv"),log);
        return chunks;
    }
}
