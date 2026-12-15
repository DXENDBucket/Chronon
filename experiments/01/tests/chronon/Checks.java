package chronon;

import java.util.*;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.decoration.ArmorStand;
import net.minecraft.world.phys.AABB;

/** Test-only reflection keeps verifier code out of the timed artifact. */
public final class Checks {
    private static final List<Entity> live = new ArrayList<>();
    private static final List<String> log = new ArrayList<>();
    private static Fixture f;
    private static AABB box;
    private static ServerLevel world;
    private static java.lang.reflect.Method invalidate;

    private static void dirty(Entity a) throws Exception {
        invalidate.invoke(f,a.getBoundingBox());
    }

    private static Entity add(double x, double z) throws Exception {
        Entity a = new ArmorStand(world,x,10,z);
        if (!world.addFreshEntity(a)) throw new AssertionError();
        live.add(a);
        dirty(a);
        return a;
    }

    private static void check(String name) {
        int prior = f.reused;
        for (int pass=0; pass<2; pass++) {
            final int parity = pass;
            List<Entity> seen = new ArrayList<>(), actual = new ArrayList<>();
            List<Entity> expected = world.getEntities((Entity)null,box,
                e -> {seen.add(e); return (live.indexOf(e)&1)==parity;});
            List<Entity> result = f.query(0,e -> {actual.add(e); return (live.indexOf(e)&1)==parity;});
            var brute = live.stream().filter(e -> e.getBoundingBox().intersects(box)).toList();
            if (!seen.equals(actual) || !expected.equals(result) ||
                seen.size()!=brute.size() || !seen.containsAll(brute))
                throw new AssertionError(name);
        }
        if (f.reused==prior) throw new AssertionError("no reuse "+name);
        log.add(name + " OK; cache hits " + (f.reused-prior));
    }

    public static void run(ServerLevel level) throws Exception {
        world = level;
        f = new Fixture(level,0,1,false,0,true);
        var field = Fixture.class.getDeclaredField("boxes");
        field.setAccessible(true);
        box = ((AABB[])field.get(f))[0];
        invalidate = Fixture.class.getDeclaredMethod("invalidate",AABB.class);
        invalidate.setAccessible(true);
        double x=box.minX+1, z=box.minZ+1;
        check("empty");
        Entity a=add(x,z), b=add(x,z);
        check("spawn");
        f.move(a,2,2);
        check("teleport out");
        f.move(a,x,z);
        check("teleport back after section reordering");
        f.move(a,x+1.25,z);
        check("strict face contact");
        dirty(a);
        a.setBoundingBox(a.getBoundingBox().inflate(0.125));
        dirty(a);
        check("expand without position change");
        dirty(a);
        a.setBoundingBox(a.getBoundingBox().deflate(0.125));
        dirty(a);
        check("shrink");
        f.move(b,2,2);
        f.move(b,60,60);
        f.move(b,x,z);
        check("three moves in same tick");
        dirty(b);
        b.discard();
        live.remove(b);
        check("discard");
        java.nio.file.Files.write(java.nio.file.Path.of("checks.txt"),log);
    }
}
