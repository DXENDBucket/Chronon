package dev.chronon.client;

import java.io.*;
import java.net.URI;
import java.net.HttpURLConnection;
import java.nio.file.*;
import java.security.*;
import java.util.*;
import java.util.function.Consumer;
import static java.nio.charset.StandardCharsets.UTF_8;

/** One pinned vanilla version. Generate a new profile only from verified, unmodified metadata. */
final class Install {
    static final String ID="1.21.1-Chronon-Demo"+Glass.DEMO;
    static final String LIB="dev/chronon/chronon-client/0.10.0/chronon-client-0.10.0.jar";
    private static final String META="02bb3d186d882ba9780d45aad8da0a8a2d1aedddec9aadd60f3c1bdf7cc827fb";
    private static final String GAME="499f6897d1837516680f3114072d8106e11c9adcd933fe5cf051b551089b0c99";
    private static final String JSON_URL="https://piston-meta.mojang.com/v1/packages/44d9cc2011ee7a1372c8cb372903982de2ca9c90/1.21.1.json";
    private static final String GAME_URL="https://piston-data.mojang.com/v1/objects/30c73b1c5da787909b2f73340419fdf13b9def88/client.jar";

    static String digest(byte[] data,String algorithm) {
        try { return HexFormat.of().formatHex(MessageDigest.getInstance(algorithm).digest(data)); }
        catch(NoSuchAlgorithmException e) { throw new AssertionError(e); }
    }
    private static byte[] read(InputStream in,int size) throws IOException {
        try(in) {
            var data=in.readNBytes(size+1);
            if(data.length!=size) throw new IOException("文件长度不符");
            return data;
        }
    }
    private static byte[] get(Path root,boolean client,boolean online,Consumer<String> status) throws IOException {
        var ext=client?".jar":".json";
        var label=client?"原版客户端":"版本清单";
        String hash=client?GAME:META;
        int size=client?26836906:38408;
        var gradle=Path.of(System.getProperty("user.home"),".gradle","caches","neoformruntime","artifacts");
        var files=List.of(root.resolve("versions/1.21.1/1.21.1"+ext),
                gradle.resolve("minecraft_1.21.1_"+(client?"client.jar":"version_manifest.json")));
        for(var path:files) {
            if(!Files.isRegularFile(path,LinkOption.NOFOLLOW_LINKS) || Files.size(path)!=size) continue;
            byte[] data=read(Files.newInputStream(path),size);
            if(hash.equals(digest(data,"SHA-256"))) {
                status.accept("已核验本地"+label);
                return data;
            }
        }
        if(!online) throw new IOException("未找到匹配的"+label+"，请勾选允许下载");
        status.accept("正在从 Mojang 下载"+label);
        var connection=(HttpURLConnection)URI.create(client?GAME_URL:JSON_URL).toURL().openConnection();
        connection.setConnectTimeout(12000);
        connection.setReadTimeout(30000);
        connection.setInstanceFollowRedirects(false);
        try {
            if(connection.getResponseCode()!=200) throw new IOException("Mojang 下载失败 "+connection.getResponseCode());
            byte[] data=read(connection.getInputStream(),size);
            if(!hash.equals(digest(data,"SHA-256"))) throw new IOException(label+"校验失败");
            return data;
        } finally { connection.disconnect(); }
    }

    private static String edit(String text,String match,String replacement) throws IOException {
        int index=text.indexOf(match);
        if(index<0 || text.lastIndexOf(match)!=index) throw new IOException("版本清单字段不匹配");
        return text.replace(match,replacement);
    }
    private static byte[] profile(byte[] metadata,byte[] boot) throws IOException {
        var s=new String(metadata,UTF_8);
        s=edit(s,"\"id\": \"1.21.1\"","\"id\": \""+ID+"\"");
        s=edit(s,"\"mainClass\": \"net.minecraft.client.main.Main\"","\"mainClass\": \"dev.chronon.client.Bootstrap\"");
        s=edit(s,"\"${version_type}\"","\"Chronon Demo "+Glass.DEMO+"\"");
        String library="""
            {"name":"dev.chronon:chronon-client:0.10.0","downloads":{"artifact":{
            "path":"%s","sha1":"%s","size":%d,"url":""}}},
            """.formatted(LIB,digest(boot,"SHA-1"),boot.length);
        return edit(s,"\"libraries\": [","\"libraries\": ["+library).getBytes(UTF_8);
    }
    private static Path directory(Path root,String relative) throws IOException {
        Path p=root;
        for(Path name:Path.of(relative)) {
            p=p.resolve(name);
            if(!Files.exists(p,LinkOption.NOFOLLOW_LINKS)) Files.createDirectory(p);
            if(Files.isSymbolicLink(p) || !Files.isDirectory(p) || !p.toRealPath().startsWith(root))
                throw new IOException("目录超出所选游戏目录或不可用 "+name);
        }
        return p;
    }
    static void run(Path selection,boolean online,Consumer<String> status) throws IOException {
        Path root=selection.toRealPath();
        if(!Files.isDirectory(root.resolve("versions")) || !Files.isDirectory(root.resolve("libraries")))
            throw new IOException("请选择含 versions 和 libraries 的 .minecraft 目录");
        Path versions=directory(root,"versions"),target=versions.resolve(ID);
        if(Files.exists(target,LinkOption.NOFOLLOW_LINKS)) throw new IOException("已有 "+ID+"，已保留原文件");
        byte[] json=get(root,false,online,status);
        byte[] jar=get(root,true,online,status);
        byte[] boot;
        try(var in=Install.class.getResourceAsStream("/chronon-client.jar")) {
            if(in==null) throw new IOException("安装器缺少客户端入口");
            boot=in.readAllBytes();
        }
        byte[] spec=profile(json,boot);
        Path lib=directory(root,"libraries/"+LIB.substring(0,LIB.lastIndexOf('/'))).resolve(Path.of(LIB).getFileName());
        boolean existing=Files.exists(lib,LinkOption.NOFOLLOW_LINKS);
        if(existing && (!Files.isRegularFile(lib,LinkOption.NOFOLLOW_LINKS) || Files.size(lib)!=boot.length ||
                        !Arrays.equals(boot,Files.readAllBytes(lib))))
            throw new IOException("已有不同的 Chronon 客户端库，已停止安装");
        status.accept("写入独立版本 "+ID);
        Path staging=Files.createTempDirectory(versions,".chronon-");
        Path game=staging.resolve(ID+".jar"),manifest=staging.resolve(ID+".json");
        boolean published=false;
        try {
            Files.write(game,jar,StandardOpenOption.CREATE_NEW);
            Files.write(manifest,spec,StandardOpenOption.CREATE_NEW);
            if(!existing) {
                Path temp=Files.createTempFile(lib.getParent(),".chronon-",".tmp");
                try {
                    Files.write(temp,boot);
                    Files.move(temp,lib);
                } finally { Files.deleteIfExists(temp); }
            }
            // Publish last without REPLACE_EXISTING, even when two installers race.
            Files.move(staging,target);
            published=true;
        } finally {
            if(!published) {
                Files.deleteIfExists(manifest);
                Files.deleteIfExists(game);
                Files.deleteIfExists(staging);
            }
        }
        status.accept("安装完成。刷新启动器，在版本列表中选择 "+ID);
    }
}
