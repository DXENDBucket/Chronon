package research.deadlines;

import java.io.*;
import java.nio.file.*;
import java.security.*;
import java.util.*;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.locks.LockSupport;
import net.minecraft.nbt.*;
import net.minecraft.server.MinecraftServer;
import net.minecraft.world.item.Items;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.chunk.storage.*;
import static research.deadlines.Pipeline.*;

public final class Bench21 {
    static final int fork=Integer.getInteger("chronon.fork");
    static final Path source=Path.of("fixture/r.6.6.mca"), target=Path.of("scratch/r.6.6.mca");
    static final StringBuilder timings=new StringBuilder("id,seq,row,x,z,due,request,begin,ready,commit,leave,done,worker,zlib,capacity\n");
    static final StringBuilder runs=new StringBuilder("id,scene,pass,mode,n,elapsed,close,cpu,alloc,heap,sync,digest\n");
    static boolean sync;
    static int id;

    static RegionFile open(Path path) throws IOException {
        return new RegionFile(new RegionStorageInfo("world",Level.OVERWORLD,"chunk"),path,path.getParent(),sync);
    }

    static List<Input> inputs(int scene) throws IOException {
        var result=new ArrayList<Input>();
        try (RegionFile original=open(source)) {
            for (String line:Files.readAllLines(Path.of("trace"+scene+".csv"))) {
                String[] v=line.split(",");
                var pos=new ChunkPos(Integer.parseInt(v[2]),Integer.parseInt(v[3]));
                try (var stream=original.getChunkDataInputStream(pos)) {
                    var tag=NbtIo.read(stream);
                    CompoundTag barrel=null;
                    for (Tag t:tag.getList("block_entities",Tag.TAG_COMPOUND)) {
                        var entity=(CompoundTag)t;
                        if (entity.getInt("x")==pos.x*16+6 && entity.getInt("y")==-64 &&
                            entity.getInt("z")==pos.z*16+6) {
                            if (barrel!=null) throw new IOException("duplicate "+pos);
                            barrel=entity;
                        }
                    }
                    if (barrel==null || barrel.getList("Items",Tag.TAG_COMPOUND).size()!=1)
                        throw new IOException("barrel "+pos);
                    var item=barrel.getList("Items",Tag.TAG_COMPOUND).getCompound(0);
                    if (tag.getInt("xPos")!=pos.x || tag.getInt("zPos")!=pos.z ||
                        !barrel.getString("id").equals("minecraft:barrel") ||
                        !item.getString("id").equals("minecraft:copper_ingot") ||
                        item.getInt("Slot")!=((pos.z-200)*32+pos.x-192)%27 ||
                        item.getInt("count")!=pos.x-191) throw new IOException("fixture "+pos);
                    item.putInt("count",pos.x-190);
                    result.add(new Input(Integer.parseInt(v[0]),Long.parseLong(v[1]),pos,tag));
                }
            }
        }
        return result;
    }

    // Reopen after close. Check both logical tags and exact on-disk payloads in input order.
    static String check(List<Input> inputs, Job[] jobs, int limit) throws Exception {
        var hash=MessageDigest.getInstance("SHA-256");
        try (var file=open(target); var original=open(source); var disk=new RandomAccessFile(target.toFile(),"r")) {
            for (int i=0;i<jobs.length;i++) {
                var input=inputs.get(i);
                var pos=input.pos();
                try (var stream=file.getChunkDataInputStream(pos); var prior=original.getChunkDataInputStream(pos)) {
                    var expected=i<limit ? input.tag() : NbtIo.read(prior);
                    if (!expected.equals(NbtIo.read(stream))) throw new IOException("disk "+pos);
                }
                if (i>=limit) continue;
                disk.seek(4L*((pos.x&31)+32*(pos.z&31)));
                int sector=disk.readInt()>>>8;
                disk.seek(4096L*sector);
                int n=disk.readInt()-1;
                if (n!=jobs[i].length || disk.readByte()!=2) throw new IOException("size "+pos);
                byte[] bytes=new byte[n];
                disk.readFully(bytes);
                hash.update(bytes);
            }
        }
        return HexFormat.of().formatHex(hash.digest());
    }

    static String sample(Pipeline pipeline,List<Input> inputs,int scene,int pass,int fail) throws Exception {
        Files.copy(source,target,StandardCopyOption.REPLACE_EXISTING);
        int mode=pipeline.count;
        int count=fail==0 ? inputs.size() : 12;
        Job[] jobs=new Job[count];
        long cpu,alloc,start,finish;
        try (Output out=new Output(target,sync,mode==0,fail)) {
            cpu=pipeline.cpu();
            alloc=pipeline.alloc();
            start=System.nanoTime();
            for (int i=0;i<count;i++) {
                Input input=inputs.get(i);
                if (fail==0 && scene!=0) {
                    long remain;
                    while ((remain=start+input.due()-System.nanoTime())>0)
                        LockSupport.parkNanos(remain);
                }
                jobs[i]=pipeline.submit(out,input,i);
            }
            for (var job:jobs) {
                try {
                    job.result.get();
                    if (fail!=0 && job.seq>=3) throw new IOException("unexpected success");
                } catch (ExecutionException ex) {
                    if (fail==0 || job.seq<3 || job.done!=0) throw ex;
                    Throwable cause=ex;
                    while (cause.getCause()!=null) cause=cause.getCause();
                    if (!((fail==1 ? "encode test" : "commit test").equals(cause.getMessage()))) throw ex;
                }
            }
            finish=System.nanoTime();
            cpu=pipeline.cpu()-cpu;
            alloc=pipeline.alloc()-alloc;
            if (out.next!=(fail==0 ? count : 3)) throw new IOException("commit count");
        }
        long closed=System.nanoTime();
        long heap=Runtime.getRuntime().totalMemory()-Runtime.getRuntime().freeMemory();
        String digest=check(inputs,jobs,fail==0 ? count : 3);
        if (fail!=0) return digest;
        if (scene==40 && pass==1 && mode==fork%3) Files.copy(target,Path.of("reload.mca"));
        runs.append(id+","+scene+","+pass+","+mode+","+count+","+(finish-start)+","+(closed-finish)+","+
                    cpu+","+alloc+","+heap+","+sync+","+digest+"\n");
        for (var job:jobs) {
            var input=job.input;
            var pos=input.pos();
            timings.append(id+","+job.seq+","+input.row()+","+pos.x+","+pos.z+","+
                    (scene==0 ? 0 : input.due())+","+(job.request-start)+","+(job.begin-start)+","+
                    (job.ready-start)+","+(job.commit-start)+","+(job.leave-start)+","+(job.done-start)+","+
                    job.worker+","+job.length+","+job.capacity+"\n");
        }
        System.out.println("SAMPLE21 "+id+" "+scene+" "+mode+" "+(finish-start));
        id++;
        return digest;
    }

    static void reload(MinecraftServer server) throws Exception {
        var changed=new HashSet<ChunkPos>();
        for (var input:inputs(40)) changed.add(input.pos());
        if (changed.size()!=480) throw new IOException("reload count");
        var level=server.overworld();
        Barrels.load(level,false);
        for (int i=0;i<Barrels.N;i++) {
            var c=Barrels.barrel(level,i);
            int n=1+i%32+(changed.contains(Barrels.position(i)) ? 1 : 0);
            for (int j=0;j<27;j++) {
                var stack=c.getItem(j);
                if (j==i%27 ? !stack.is(Items.COPPER_INGOT) || stack.getCount()!=n : !stack.isEmpty())
                    throw new IOException("inventory "+i+" slot "+j);
            }
        }
        System.out.println("RELOAD21 "+(-1-fork));
    }

    public static void run(MinecraftServer server) throws Exception {
        sync=server.forceSynchronousWrites();
        if (RegionFileVersion.getSelected()!=RegionFileVersion.VERSION_DEFLATE) throw new IOException("format");
        if (fork<0) {
            reload(server);
            return;
        }
        Files.createDirectory(target.getParent());
        try (var raw=new Pipeline(0); var one=new Pipeline(1); var two=new Pipeline(2)) {
            Pipeline[] paths={raw,one,two};
            var full=inputs(40);
            for (Pipeline path:paths) {
                sample(path,full,0,-1,1);
                sample(path,full,0,-1,2);
                sample(path,full,0,-1,0);
            }
            int[] scenes={32,40,-24,0};
            Map<Integer,String> reference=new HashMap<>();
            for (int pass=0;pass<2;pass++) {
                for (int j=0;j<scenes.length;j++) {
                    int index=(fork+(pass==0 ? j : 3-j))%4;
                    int scene=scenes[index];
                    var list=scene==40 || scene==0 ? full : inputs(scene);
                    for (int k=0;k<3;k++) {
                        int mode=(fork+index+(pass==0 ? k : 2-k))%3;
                        String digest=sample(paths[mode],list,scene,pass,0);
                        if (reference.containsKey(scene) && !reference.get(scene).equals(digest))
                            throw new IOException("payload drift "+scene);
                        reference.put(scene,digest);
                    }
                }
            }
            if (!reference.get(0).equals(reference.get(40))) throw new IOException("different saturation input");
        }
        Files.writeString(Path.of("timings.csv"),timings);
        Files.writeString(Path.of("runs.csv"),runs);
        System.out.println("DONE21 "+fork);
    }
}
