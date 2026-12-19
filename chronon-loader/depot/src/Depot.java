package chronon.live;

import java.util.*;
import static chronon.live.Ledger.require;

/** Physical bank plus sparse local address. A null rule preserves the ordinary outlet. */
final class Depot {
    static final int LIMIT=100_000_000, SLOTS=65_536, CAP=4096, MAGIC=0x43480803;
    static final String[] FILTER={"all","stone","slate"};
    record Rule(int bank,int slot,int capacity,int filter) {
        Rule {
            require(bank>=0 && bank<Layout.MAX && slot>=0 && slot<LIMIT);
            require(capacity>=0 && capacity<=CAP && filter>=0 && filter<=2);
            require(capacity==0 || filter==0);
        }
        boolean ship() { return capacity==0; }
        String label() {
            return (ship()?"ship":"store")+" "+bank+" "+slot+" "+(ship()?FILTER[filter]:capacity);
        }
    }
    private static final class Cell {
        int cap,stone,slate;
        int count() { return stone+slate; }
    }
    private final Rule[] route=new Rule[Layout.MAX];
    private final NavigableMap<Long,Cell> cells=new TreeMap<>();
    private final long[] totals=new long[4];
    long total(int i) { return totals[i]; }
    int size() { return cells.size(); }
    Rule rule(int p) { return route[p]; }
    void route(int p,Rule r) { route[p]=r; }
    // A local factory does not imply a local transfer. The selected outlet
    // can depend on a second dock even when the input belongs to this one.
    static boolean local(int p,int owner,Rule r,int mode) {
        return p==owner && (r==null || (mode&Layout.OUT)==0 || r.bank==p);
    }
    private static long key(int bank,int slot) { return (long)bank*LIMIT+slot; }
    private Cell at(Rule r) { return cells.get(key(r.bank,r.slot)); }
    int count(Rule r) {
        var c=at(r);
        return c==null?0:c.count();
    }
    String balance(int bank,int slot) {
        var c=cells.get(key(bank,slot));
        return c==null?"0,0,0":c.stone+","+c.slate+","+c.cap;
    }
    String counters() {
        return "cells="+size()+" put="+totals[0]+","+totals[1]+" pick="+totals[2]+","+totals[3];
    }
    int store(Rule r,Ledger b,int id) {
        require(!r.ship());
        int kind=b.next(id);
        if(kind==0) return 0;
        var cell=at(r);
        if(cell==null) {
            if(size()>=SLOTS) return -3;
            cell=new Cell();
            cell.cap=r.capacity;
            cells.put(key(r.bank,r.slot),cell);
        }
        if(cell.cap!=r.capacity || cell.count()>=cell.cap) return -3;
        b.give(id,kind);
        if(kind==1) cell.stone++; else cell.slate++;
        totals[kind-1]++;
        return kind;
    }
    int pick(Rule r,Module.Select select) {
        require(r.ship());
        var cell=at(r);
        if(cell==null) return 0;
        int kind=select.kind(r.filter,cell.stone,cell.slate);
        require(kind==(cell.stone>0 && r.filter!=2?1:cell.slate>0 && r.filter!=1?2:0));
        return kind;
    }
    void delivered(Rule r,int kind) {
        var c=at(r);
        require(r.ship() && c!=null && (r.filter==0 || r.filter==kind));
        if(kind==1) { require(c.stone>0); c.stone--; }
        else { require(kind==2 && c.slate>0); c.slate--; }
        totals[kind+1]++;
        if(c.count()==0) cells.remove(key(r.bank,r.slot));
    }

    // Sorted canonical rows. No empty slots and no object graphs cross the storage boundary.
    int[] image() {
        int n=0;
        for(var r:route) if(r!=null) n++;
        int[] v=new int[12+5*(n+cells.size())];
        v[0]=MAGIC;
        v[1]=n;
        v[2]=cells.size();
        int i=3;
        for(long total:totals) { v[i++]=(int)(total>>>32); v[i++]=(int)total; }
        for(int p=0;p<route.length;p++) {
            var r=route[p];
            if(r==null) continue;
            v[i++]=p; v[i++]=r.bank; v[i++]=r.slot; v[i++]=r.capacity; v[i++]=r.filter;
        }
        for(var e:cells.entrySet()) {
            var c=e.getValue();
            v[i++]=(int)(e.getKey()/LIMIT); v[i++]=(int)(e.getKey()%LIMIT);
            v[i++]=c.cap; v[i++]=c.stone; v[i++]=c.slate;
        }
        v[i]=Ledger.checksum(v);
        return v;
    }
    static Depot restore(int[] v,Ledger b,Layout layout) {
        require(v.length>=12 && v[0]==MAGIC && v[1]>=0 && v[1]<=Layout.MAX &&
                v[2]>=0 && v[2]<=SLOTS && v.length==12+5*(v[1]+v[2]) &&
                v[v.length-1]==Ledger.checksum(v));
        var d=new Depot();
        int i=3;
        for(int j=0;j<4;j++) {
            long t=((long)v[i++]<<32)|Integer.toUnsignedLong(v[i++]);
            require(t>=0);
            d.totals[j]=t;
        }
        int prev=-1;
        for(int j=0;j<v[1];j++) {
            int p=v[i++];
            require(p>prev && p<Layout.MAX && layout.dock(p)!=null);
            d.route(p,new Rule(v[i++],v[i++],v[i++],v[i++]));
            prev=p;
        }
        long last=-1,stone=0,slate=0;
        for(int j=0;j<v[2];j++) {
            int bank=v[i++],slot=v[i++];
            long key=key(bank,slot);
            require(bank>=0 && bank<Layout.MAX && slot>=0 && slot<LIMIT && key>last);
            var c=new Cell();
            c.cap=v[i++]; c.stone=v[i++]; c.slate=v[i++];
            require(c.cap>=1 && c.cap<=CAP && c.stone>=0 && c.stone<=c.cap &&
                    c.slate>=0 && c.slate<=c.cap && c.count()>0 && c.count()<=c.cap);
            stone+=c.stone; slate+=c.slate;
            d.cells.put(key,c);
            last=key;
        }
        require(d.total(0)<=b.completed(1) && d.total(1)<=b.completed(2) &&
                d.total(0)-d.total(2)==stone && d.total(1)-d.total(3)==slate);
        return d;
    }
}
