import dev.chronon.api.SpatialPlan;
import dev.chronon.api.SpatialPlan.Box;
import java.util.*;

public final class SpatialTest {
    private static void compare(SpatialPlan plan, List<Box> targets, Box entity) {
        boolean[] seen = new boolean[targets.size()];
        plan.forEachMatch(entity, i -> {
            if (seen[i]) throw new AssertionError("duplicate " + i);
            seen[i] = true;
        });
        for (int i=0; i<seen.length; i++) {
            Box b=targets.get(i);
            boolean hit=entity.maxX()>b.minX() && entity.minX()<b.maxX()
                && entity.maxY()>b.minY() && entity.minY()<b.maxY()
                && entity.maxZ()>b.minZ() && entity.minZ()<b.maxZ();
            if (seen[i]!=hit) throw new AssertionError(entity+" vs "+b);
        }
    }

    public static void main(String[] args) {
        if (SpatialPlan.compile(List.of()).isPresent()) throw new AssertionError();
        Box huge=new Box(-70,0,0,70,1,1);
        if (SpatialPlan.compile(List.of(huge)).isPresent()) throw new AssertionError();
        Box full=new Box(-64,-64,-64,64,64,64);
        if (SpatialPlan.compile(Collections.nCopies(300,full)).isPresent()) throw new AssertionError();
        try {
            new Box(0,0,0,1,Double.NaN,1);
            throw new AssertionError("NaN accepted");
        } catch (IllegalArgumentException expected) {}
        var targets = new ArrayList<Box>();
        var rng = new Random(100);
        targets.add(full);
        targets.add(new Box(-2,0,-2,0,2,0));
        targets.add(targets.get(1));
        targets.add(new Box(0,0,0,0,0,0));
        for (int i=0;i<256;i++) {
            double x=rng.nextInt(110)-55, y=rng.nextInt(40)-20, z=rng.nextInt(110)-55;
            targets.add(new Box(x,y,z,x+rng.nextDouble(8),y+2,z+rng.nextDouble(8)));
        }
        var plan = SpatialPlan.compile(targets).orElseThrow();
        compare(plan,targets,new Box(-500,-500,-500,500,500,500));
        compare(plan,targets,new Box(0,0,-2,1,2,0));
        compare(plan,targets,new Box(-2,2,-2,0,3,0));
        compare(plan,targets,new Box(-1,1,-1,0,2,0));
        for (int t=0;t<10000;t++) {
            double x=rng.nextDouble(-90,90),y=rng.nextDouble(-32,32),z=rng.nextDouble(-90,90);
            compare(plan,targets,new Box(x,y,z,x+rng.nextDouble(10),y+3,z+rng.nextDouble(10)));
        }
        System.out.println("SpatialPlan: 10004 x 260 pairs, no misses or duplicates");
    }
}
