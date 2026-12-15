package chronon.core;

import java.nio.ByteBuffer;
import java.util.Arrays;

/** Java reference for the single-writer, 32 x 32 change mask. */
public final class DirtyGrid {
    private final int[] rows = new int[32];

    public static void pack(ByteBuffer data, int offset, double x0, double z0, double x1, double z1) {
        if (x0 > x1 || z0 > z1) throw new IllegalArgumentException("inverted rectangle");
        data.put(offset,     (byte)Sensors.cell(x0));
        data.put(offset + 1, (byte)Sensors.cell(x1));
        data.put(offset + 2, (byte)Sensors.cell(z0));
        data.put(offset + 3, (byte)Sensors.cell(z1));
    }

    /** Layout v1 contains q rectangles, q output bytes, then changed rectangles. */
    public void invalidate(ByteBuffer data, int q, int used) {
        if (q < 0 || used < 0 || q > used / 5 || used > data.limit() || (used - q * 5) % 4 != 0)
            throw new IllegalArgumentException("bad frame length");
        Arrays.fill(rows, 0);
        for (int pos = q * 5; pos < used; pos += 4) {
            int mask = mask(data, pos);
            int end = data.get(pos + 3);
            for (int z = data.get(pos + 2); z <= end; z++) rows[z] |= mask;
        }
        for (int i = 0; i < q; i++) {
            int pos = 4 * i;
            int mask = mask(data, pos);
            int end = data.get(pos + 3);
            byte hit = 0;
            for (int z = data.get(pos + 2); z <= end; z++) {
                if ((rows[z] & mask) != 0) {
                    hit = 1;
                    break;
                }
            }
            data.put(4 * q + i, hit);
        }
    }

    private static int mask(ByteBuffer data, int pos) {
        int a = data.get(pos), b = data.get(pos+1), c = data.get(pos+2), d = data.get(pos+3);
        if (a < 0 || a > b || b >= 32 || c < 0 || c > d || d >= 32)
            throw new IllegalArgumentException("bad cell range");
        return (-1 << a) & (-1 >>> (31 - b));
    }
}
