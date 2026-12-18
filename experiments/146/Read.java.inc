public static Object project(Object original,Object box,int slot) {
        return active==null?original:active.project(original,box,slot);
    }

    private static byte[] container(byte[] raw) {
        var in=new ClassReader(raw);
        var out=new ClassWriter(in,ClassWriter.COMPUTE_MAXS);
        int[] count={0};
        String stack=Agent.names.getProperty("ItemStack");
        in.accept(new ClassVisitor(Opcodes.ASM8,out) {
            public MethodVisitor visitMethod(int access,String key,String desc,String sig,String[] thrown) {
                var parent=super.visitMethod(access,key,desc,sig,thrown);
                if (!key.equals(Agent.names.getProperty("getItem")) || !desc.equals("(I)L"+stack+";")) return parent;
                return new MethodVisitor(Opcodes.ASM8,parent) {
                    public void visitInsn(int op) {
                        if (op==Opcodes.ARETURN) {
                            count[0]++;
                            super.visitVarInsn(Opcodes.ALOAD,0);
                            super.visitVarInsn(Opcodes.ILOAD,1);
                            super.visitMethodInsn(Opcodes.INVOKESTATIC,"chronon/host/Probe","project",
                                "(Ljava/lang/Object;Ljava/lang/Object;I)Ljava/lang/Object;",false);
                            super.visitTypeInsn(Opcodes.CHECKCAST,stack);
                        }
                        super.visitInsn(op);
                    }
                };
            }
        },0);
        if (count[0]==0) return new byte[0];
        return out.toByteArray();
    }
