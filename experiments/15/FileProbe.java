import com.sun.management.ThreadMXBean;
import java.io.ByteArrayOutputStream;
import java.lang.management.ManagementFactory;
import java.nio.file.*;
import java.util.Arrays;
import net.minecraft.Util;
import net.minecraft.nbt.*;

/** Standalone synchronous file operations in a temporary working directory. */
public final class FileProbe {
    public static void main(String[] args) throws Exception {
        int fork = Integer.parseInt(args[0]);
        Path file = Path.of("level.dat"), backup = Path.of("level.dat_old");
        CompoundTag data = NbtIo.readCompressed(file, NbtAccounter.unlimitedHeap());
        var buf = new ByteArrayOutputStream();
        NbtIo.writeCompressed(data, buf);
        byte[] bytes = buf.toByteArray();
        var bean = (ThreadMXBean)ManagementFactory.getThreadMXBean();
        var log = new StringBuilder("pair,position,prepared,bytes,create,write,replace,cpu,alloc\n");
        for (int pair = -10; pair < 100; pair++) {
            for (int pos = 0; pos < 2; pos++) {
                int prepared = (pair + pos + fork) & 1;
                long cpu = bean.getCurrentThreadCpuTime(), mem = bean.getCurrentThreadAllocatedBytes();
                long a = System.nanoTime();
                Path tmp = Files.createTempFile(file.toAbsolutePath().getParent(), "level", ".dat");
                long b = System.nanoTime();
                if (prepared == 0) NbtIo.writeCompressed(data, tmp);
                else try (var stream = Files.newOutputStream(tmp)) { stream.write(bytes); }
                long c = System.nanoTime();
                Util.safeReplaceFile(file, tmp, backup);
                long d = System.nanoTime();
                long alloc = bean.getCurrentThreadAllocatedBytes() - mem;
                long used = bean.getCurrentThreadCpuTime() - cpu;
                if (Files.exists(tmp) || !Arrays.equals(bytes, Files.readAllBytes(file)) ||
                        !Files.exists(backup) || (pair > -10 && !Arrays.equals(bytes, Files.readAllBytes(backup))))
                    throw new AssertionError("bad rotation");
                log.append(pair+","+pos+","+prepared+","+bytes.length+","+(b-a)+","+(c-b)+","+(d-c)+","+used+","+alloc+"\n");
            }
        }
        if (!data.equals(NbtIo.readCompressed(file, NbtAccounter.unlimitedHeap()))) throw new AssertionError("NBT");
        Files.writeString(Path.of("files.csv"), log);
    }
}
