package dev.chronon.meter;

import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.Commands;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerPlayer;
import net.neoforged.fml.common.Mod;
import net.neoforged.neoforge.common.NeoForge;
import net.neoforged.neoforge.event.RegisterCommandsEvent;

@Mod("chronon_meter")
public final class Meter {
    public Meter() {
        NeoForge.EVENT_BUS.addListener(Meter::register);
    }

    private static void register(RegisterCommandsEvent event) {
        event.getDispatcher().register(Commands.literal("chronon")
                .requires(Meter::canRead)
                .executes(context -> {
                    CommandSourceStack source = context.getSource();
                    TickWindow stats = TickWindow.read(source.getServer().getTickTimesNanos());
                    source.sendSuccess(() -> Component.literal(stats.message()), false);
                    return stats.count();
                }));
    }

    private static boolean canRead(CommandSourceStack source) {
        return source.hasPermission(2) || (source.getEntity() instanceof ServerPlayer player
                && source.getServer().isSingleplayerOwner(player.getGameProfile()));
    }
}
