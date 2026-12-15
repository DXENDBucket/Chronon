package dev.chronon.api;

import java.util.List;
import java.util.Optional;
import java.util.function.IntConsumer;

/**
 * Immutable reverse index for a local group of 3D boxes. Slots are the indices
 * in the input list, including duplicate ranges. No persistent entity state.
 */
public final class SpatialPlan {
    public record Box(double minX, double minY, double minZ, double maxX, double maxY, double maxZ) {
        public Box {
            if (!axis(minX,maxX) || !axis(minY,maxY) || !axis(minZ,maxZ))
                throw new IllegalArgumentException("non-finite or inverted box");
        }

        private static boolean axis(double min, double max) {
            return Double.isFinite(min) && Double.isFinite(max) && min <= max;
        }

        public boolean intersects(Box other) {
            return minX < other.maxX && maxX > other.minX
                && minZ < other.maxZ && maxZ > other.minZ
                && minY < other.maxY && maxY > other.minY;
        }

        private Box union(Box b) {
            return new Box(Math.min(minX,b.minX),Math.min(minY,b.minY),Math.min(minZ,b.minZ),
                           Math.max(maxX,b.maxX),Math.max(maxY,b.maxY),Math.max(maxZ,b.maxZ));
        }
    }

    private static final int MAX_REFERENCES = 1 << 20;
    private final Box[] boxes;
    private final Box bounds;
    private final int width;
    private final int[] offsets, slots;

    /** Oversized or empty groups should use the caller's ordinary query path. */
    public static Optional<SpatialPlan> compile(List<Box> input) {
        if (input.isEmpty() || input.size() > MAX_REFERENCES) return Optional.empty();
        Box[] boxes = input.toArray(Box[]::new);
        Box bounds = boxes[0];
        for (Box b : boxes) bounds = bounds.union(b);
        if (bounds.maxX - bounds.minX > 128 || bounds.maxZ - bounds.minZ > 128
                || bounds.maxY - bounds.minY > 128) return Optional.empty();
        int references = 0;
        for (Box b : boxes) {
            references += (cell(b.maxX,bounds.minX) - cell(b.minX,bounds.minX) + 1)
                        * (cell(b.maxZ,bounds.minZ) - cell(b.minZ,bounds.minZ) + 1);
            if (references > MAX_REFERENCES) return Optional.empty();
        }
        return Optional.of(new SpatialPlan(boxes, bounds, references));
    }

    private static int cell(double value, double origin) {
        return (int)Math.floor((value-origin)*0.5);
    }

    private SpatialPlan(Box[] boxes, Box bounds, int references) {
        this.boxes = boxes;
        this.bounds = bounds;
        width = cell(bounds.maxX,bounds.minX)+1;
        offsets = new int[width*(cell(bounds.maxZ,bounds.minZ)+1)+1];
        slots = new int[references];
        // Two passes pack all cell memberships into one contiguous int array.
        for (Box b : boxes) visitCells(b, i -> offsets[i+1]++);
        for (int i=1; i<offsets.length; i++) offsets[i] += offsets[i-1];
        int[] cursor = offsets.clone();
        for (int i=0; i<boxes.length; i++) {
            int slot = i;
            visitCells(boxes[i], k -> slots[cursor[k]++] = slot);
        }
    }

    private void visitCells(Box b, IntConsumer action) {
        int x0=cell(b.minX,bounds.minX), x1=cell(b.maxX,bounds.minX);
        int z0=cell(b.minZ,bounds.minZ), z1=cell(b.maxZ,bounds.minZ);
        for (int z=z0; z<=z1; z++)
            for (int x=x0; x<=x1; x++) action.accept(z*width+x);
    }

    public Box bounds() { return bounds; }

    /** Reports each intersecting slot once. Order across slots is unspecified. */
    public void forEachMatch(Box entity, IntConsumer visitor) {
        if (!bounds.intersects(entity)) return;
        int x0=Math.max(0,cell(entity.minX,bounds.minX));
        int z0=Math.max(0,cell(entity.minZ,bounds.minZ));
        int x1=cell(Math.min(entity.maxX,bounds.maxX),bounds.minX);
        int z1=cell(Math.min(entity.maxZ,bounds.maxZ),bounds.minZ);
        for (int z=z0;z<=z1;z++) {
            for (int x=x0;x<=x1;x++) {
                int k=z*width+x;
                for (int j=offsets[k]; j<offsets[k+1]; j++) {
                    int slot = slots[j];
                    Box b = boxes[slot];
                    // Only the bottom-left cell of the shared rectangle emits.
                    if (x!=x0 && x!=cell(b.minX,bounds.minX)) continue;
                    if (z!=z0 && z!=cell(b.minZ,bounds.minZ)) continue;
                    if (b.intersects(entity)) visitor.accept(slot);
                }
            }
        }
    }
}
