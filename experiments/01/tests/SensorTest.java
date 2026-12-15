import chronon.core.Sensors;
import java.util.*;
import static java.lang.Math.*;

public class SensorTest {
    record Box(double x, double z, double r) {
        boolean overlaps(Box b) {
            return abs(x-b.x) < r+b.r && abs(z-b.z) < r+b.r;
        }
    }

    static final Sensors<Integer> index = new Sensors<>();
    static final Map<Integer,Box> items = new LinkedHashMap<>();

    static void dirty(Box b) {
        index.changed(b.x-b.r, b.z-b.r, b.x+b.r, b.z+b.r);
    }

    static void update(int id, Box next) {
        if (items.containsKey(id)) dirty(items.get(id));
        if (next == null) items.remove(id);
        else {
            items.put(id,next);
            dirty(next);
        }
    }

    public static void main(String[] args) {
        Random random = new Random(100);
        List<Box> queries = new ArrayList<>();
        List<Sensors<Integer>.Slot> slots = new ArrayList<>();
        for (int i=0;i<32;i++) {
            Box b = new Box(random.nextInt(32)-16, random.nextInt(32)-16, 1+random.nextInt(4));
            queries.add(b);
            slots.add(index.new Slot(b.x-b.r,b.z-b.r,b.x+b.r,b.z+b.r));
        }
        int hits=0, checks=0;
        for (int i=0;i<10000;i++) {
            int id=random.nextInt(48);
            update(id, random.nextInt(5)==0 ? null : new Box(random.nextInt(32)-16,
                random.nextInt(32)-16, 0.5 * (1+random.nextInt(8))));
            for (int j=0;j<queries.size();j++) {
                List<Integer> brute = new ArrayList<>();
                Box b = queries.get(j);
                items.forEach((k,v) -> { if (v.overlaps(b)) brute.add(k); });
                var slot = slots.get(j);
                if (slot.read()==null) {
                    slot.begin().addAll(brute);
                    slot.commit();
                } else hits++;
                if (!brute.equals(slot.read())) throw new AssertionError(i + "/" + j);
                checks++;
            }
        }
        if (hits==0 || hits==checks) throw new AssertionError();
        System.out.printf("checks=%d cached=%d ordered_mismatches=0%n",checks,hits);
    }
}
