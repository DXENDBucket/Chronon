"""Exercise the hidden client boundary without starting any native windows or changing the cursor."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import lab
import qa_pointer as guard
import live_client


class PointerTests(unittest.TestCase):
    def test_command(self):
        self.assertIn(guard.agent().name,guard.command('"javaw.exe" -Xmx2G -cp test'))
        self.assertEqual(live_client.Client.__enter__.__module__,"qa_pointer")
        with self.assertRaises(RuntimeError):guard.command("javaw.exe test")
        with self.assertRaises(RuntimeError):guard.command("javaw.exe -Xmx2G -Xmx2G")

    def test_demo12_hidden_launch(self):
        from client12_play import TimedClient
        # Stop before creating any desktop or JVM, after the Demo and guard rewrites.
        self.assertTrue(issubclass(TimedClient,live_client.Client))
        test=object.__new__(TimedClient)
        test.cmd='javaw.exe -Xmx2G --versionType "Chronon Demo 11"'
        with patch.object(live_client.Client.__base__,"__enter__",lambda child:child.cmd), \
             patch.object(guard,"agent",return_value=Path("test folder/cursor.jar")):
            cmd=test.__enter__()
        self.assertIn("Chronon Demo 12",cmd)
        self.assertEqual(cmd.count("-javaagent:"),1)
        self.assertIn('"-javaagent:test folder',cmd)
        self.assertLess(cmd.index("cursor.jar"),cmd.index("-Xmx2G"))

    def test_refuse_missing_or_old_receipt(self):
        with tempfile.TemporaryDirectory(dir=lab.ROOT/".local") as temp:
            work=Path(temp)
            with self.assertRaises(FileNotFoundError):guard.receipt(work)
            (work/"qa-pointer.csv").write_text("event,value\nguard,0\n",encoding="ascii")
            with self.assertRaises(RuntimeError):guard.receipt(work)

    def test_pinned_report_transition(self):
        from qa_history import VERSIONS,report_matches
        for key,(old,new) in VERSIONS.items():
            self.assertEqual(lab.digest(lab.ROOT/key),new)
            past={key:old,"other":"evidence"}
            now={**past,key:new}
            self.assertTrue(report_matches(past,now,key))
            for bad in ({},{key:old},{key:"different","other":"evidence"},now|{"other":"lost"}):
                self.assertFalse(report_matches(past,bad,key))
            self.assertFalse(report_matches(now,past,key))

    def test_archive_boundary(self):
        archived={"tools/live_client.py":"2c0ceb8bc01bea3e6ade13e2671b104a126ef933d4a625d705c6149cb1277819",
                  "probe":"identical"}
        current=archived|{"tools/live_client.py":lab.digest(Path(live_client.__file__))}
        self.assertTrue(guard.sources_match(archived,current))
        self.assertFalse(guard.sources_match(archived,current|{"probe":"changed"}))
        self.assertFalse(guard.sources_match(archived|{"tools/live_client.py":"wrong"},current))
        self.assertFalse(guard.sources_match(archived,current|{"tools/live_client.py":"wrong"}))

    def jvm(self,work,cp,main):
        return subprocess.run([lab.BIN/"java","--add-exports="+guard.EXPORT,
             "-javaagent:"+str(guard.agent()),"-cp",cp,main],cwd=work,capture_output=True,timeout=30)

    def test_binding(self):
        with tempfile.TemporaryDirectory(dir=lab.ROOT/".local") as temp:
            work=Path(temp)
            (work/"GLFW.java").write_text("""
package org.lwjgl.glfw;
import org.lwjgl.system.JNI;
public class GLFW {
    public static void glfwSetInputMode(long w,int k,int v){JNI.invokePV(w,k,v,1L);}
    public static void glfwSetCursorPos(long w,double x,double y){JNI.invokePV(w,x,y,1L);}
    public static void main(String[] args){
        for(int v=1;v<=4;v++)glfwSetInputMode(3,0x33001,0x34000+v);
        glfwSetCursorPos(3,4,5);
        glfwSetInputMode(3,0x33005,1);
        glfwSetInputMode(3,0x33002,1);
        if(JNI.passed!=1)throw new AssertionError();
    }
}""",encoding="ascii")
            (work/"JNI.java").write_text("""
package org.lwjgl.system;
public class JNI {
    public static int passed;
    public static void invokePV(long w,int mode,int v,long ptr){
        if(mode!=0x33002)throw new AssertionError();
        passed++;
    }
    public static void invokePV(long w,double x,double y,long ptr){throw new AssertionError();}
}""",encoding="ascii")
            subprocess.run([lab.BIN/"javac","-d",".","GLFW.java","JNI.java"],cwd=work,check=True)
            run=self.jvm(work,".","org.lwjgl.glfw.GLFW")
            self.assertEqual(run.returncode,0,run.stderr)
            self.assertEqual([v["event"] for v in guard.receipt(work)],["guard"]+4*["cursor"]+["warp","raw"])

    def test_actual_lwjgl_no_window(self):
        base=Path.home()/"Desktop/.minecraft/libraries/org/lwjgl"
        jars=[base/k/"3.3.3"/(k+"-3.3.3.jar") for k in ("lwjgl","lwjgl-glfw")]
        if not all(p.is_file() for p in jars):self.skipTest("local LWJGL not installed")
        with tempfile.TemporaryDirectory(dir=lab.ROOT/".local") as temp:
            work=Path(temp)
            run=self.jvm(work,os.pathsep.join(map(str,jars)),"-version")
            self.assertEqual(run.returncode,0,run.stderr)
            self.assertEqual(len(guard.receipt(work)),1)


if __name__=="__main__":unittest.main()
