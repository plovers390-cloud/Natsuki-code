import discord
from discord.ext import commands
import lavalink
from lavalink.filters import LowPass, Equalizer
import re
import aiohttp
import asyncio
from typing import Optional
import datetime


def detect_platform(url: str):
    if "spotify.com" in url:
        return "spotify"
    if "soundcloud.com" in url:
        return "soundcloud"
    if "deezer.com" in url:
        return "deezer"
    if "music.apple.com" in url:
        return "apple"
    if "tidal.com" in url:
        return "tidal"
    return "youtube"
async def resolve_track(url):
        try:
         async with aiohttp.ClientSession() as session:
            async with session.get(f"https://api.spswave.com/resolve?url={url}") as resp:
                return await resp.json()
        except:
         return None

# URL Pattern
url_rx = re.compile(r'https?://(?:www\.)?.+')

class LavalinkVoiceClient(discord.VoiceClient):
    """Custom voice client for Lavalink"""
    def __init__(self, client: discord.Client, channel: discord.VoiceChannel):
        self.client = client
        self.channel = channel
        self.guild_id = channel.guild.id
        
    async def on_voice_server_update(self, data):
        lavalink_data = {
            't': 'VOICE_SERVER_UPDATE',
            'd': data
        }
        await self.client.lavalink.voice_update_handler(lavalink_data)
        
    async def on_voice_state_update(self, data):
        lavalink_data = {
            't': 'VOICE_STATE_UPDATE',
            'd': data
        }
        await self.client.lavalink.voice_update_handler(lavalink_data)
        
    async def connect(self, *, timeout: float, reconnect: bool, self_deaf: bool = True, self_mute: bool = False):
        self.client.lavalink.player_manager.create(guild_id=self.guild_id)
        await self.channel.guild.change_voice_state(channel=self.channel, self_deaf=True, self_mute=False)
        
    async def disconnect(self, *, force: bool = False):
        player = self.client.lavalink.player_manager.get(self.guild_id)
        if not force and not player.is_connected:
            return
        await self.channel.guild.change_voice_state(channel=None)
        player.channel_id = None
        self.cleanup()

class MusicControlView(discord.ui.View):
    def __init__(self, bot, player):
        super().__init__(timeout=None)
        self.bot = bot
        self.player = player

    @discord.ui.button(label="Pause", style=discord.ButtonStyle.gray)
    async def pause(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not self.player.is_playing:
            embed = discord.Embed(
                description=f"<a:ruby66:1431646044869099600> | Nothing is playing!",
                color=discord.Color.pink()
            )
            return await interaction.response.send_message(embed=embed, ephemeral=True)

        await self.player.set_pause(not self.player.paused)
        
        if self.player.paused:
            embed = discord.Embed(
                description=f"<:Natsukicheck:1438718749409673246>  | Song Paused!",
                color=discord.Color.pink()
            )
            button.label = "Resume"
            button.style = discord.ButtonStyle.green
        else:
            embed = discord.Embed(
                description=f"<:Natsukicheck:1438718749409673246>  | Song Resumed!",
                color=discord.Color.pink()
            )
            button.label = "Pause"
            button.style = discord.ButtonStyle.gray

        await interaction.message.edit(view=self)
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @discord.ui.button(label="Skip", style=discord.ButtonStyle.gray)
    async def skip(self, interaction: discord.Interaction, button: discord.ui.Button):
        # Change clicked button to green
        button.style = discord.ButtonStyle.green
        
        await self.player.skip()
        embed = discord.Embed(
            description=f"<:Natsukicheck:1438718749409673246>  | Song Skip!",
            color=discord.Color.pink()
        )
        await interaction.message.edit(view=self)
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @discord.ui.button(label="Stop", style=discord.ButtonStyle.red)
    async def stop(self, interaction: discord.Interaction, button: discord.ui.Button):
        
        self.player.queue.clear()
        await self.player.stop()
        embed = discord.Embed(
            description=f"<:Natsukicheck:1438718749409673246>  | Song Stopped!",
            color=discord.Color.pink()
        )
        await interaction.message.edit(view=self)
        await interaction.response.send_message(embed=embed, ephemeral=True)
    
    @discord.ui.button(label="Shuffle", style=discord.ButtonStyle.gray)
    async def shuffle(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not self.player.queue:
            embed = discord.Embed(
                description=f"<a:ruby66:1431646044869099600> | Queue is empty!",
                color=discord.Color.pink()
            )
            return await interaction.response.send_message(embed=embed, ephemeral=True)
        
        # Change clicked button to green
        button.style = discord.ButtonStyle.green
        
        self.player.shuffle = not self.player.shuffle
        embed = discord.Embed(
            description=f"<:Natsukicheck:1438718749409673246>  | Shuffle: {'On' if self.player.shuffle else 'Off'}",
            color=discord.Color.pink()
        )
        await interaction.message.edit(view=self)
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @discord.ui.button(label="EnableLoop", style=discord.ButtonStyle.gray)
    async def loop(self, interaction: discord.Interaction, button: discord.ui.Button):

    # Agar loop OFF hai → ON karo
     if self.player.loop == 0:
        self.player.loop = 1
        button.label = "DisableLoop"
        button.style = discord.ButtonStyle.green

        embed = discord.Embed(
            description=f"<:Natsukicheck:1438718749409673246> | Loop Enabled!",
            color=discord.Color.pink()
        )

     else:
        # Agar loop ON hai → OFF karo
        self.player.loop = 0
        button.label = "EnableLoop"
        button.style = discord.ButtonStyle.gray

        embed = discord.Embed(
            description=f"<:Natsukicheck:1438718749409673246> | Loop Disabled!",
            color=discord.Color.pink()
        )

     await interaction.message.edit(view=self)
     await interaction.response.send_message(embed=embed, ephemeral=True)

    @discord.ui.button(label="Autoplay", style=discord.ButtonStyle.gray)
    async def autoplay(self, interaction: discord.Interaction, button: discord.ui.Button):
        if hasattr(self.player, "autoplay_enabled") and self.player.autoplay_enabled:
            self.player.autoplay_enabled = False
            button.style = discord.ButtonStyle.gray
            embed = discord.Embed(
                description=f"<:Natsukicheck:1438718749409673246> | Autoplay Features Comming soon!",
                color=discord.Color.pink()
            )
        else:
            self.player.autoplay_enabled = True
            button.style=discord.ButtonStyle.gray
            embed=discord.Embed(
                description=f"<:Natsukicheck:1438718749409673246>  | **Autoplay Features Comming soon!**",
                color=discord.Color.pink()
            )
        
        await interaction.message.edit(view=self)
        await interaction.response.send_message(embed=embed, ephemeral=True)



    @discord.ui.button(label="Queue", style=discord.ButtonStyle.gray)
    async def queue(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not self.player.queue:
            embed = discord.Embed(
                description=f"<a:ruby66:1431646044869099600> | Queue is empty!",
                color=discord.Color.pink()
            )
            return await interaction.response.send_message(embed=embed, ephemeral=True)
        
        description = "\n".join(
            f"`{i+1}.` {t.title}" for i, t in enumerate(self.player.queue[:10])
        )
        embed = discord.Embed(
            description=description,
            color=discord.Color.pink()
        )
        await interaction.message.edit(view=self)
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @discord.ui.button(label="Bass", style=discord.ButtonStyle.gray)
    async def bass(self, interaction: discord.Interaction, button: discord.ui.Button):

        if hasattr(self.player, "bass_enabled") and self.player.bass_enabled:

            await self.player.clear_filters()
            self.player.bass_enabled = False
            button.style = discord.ButtonStyle.gray
            embed = discord.Embed(
            description=f'<:Natsukicheck:1438718749409673246> | Bass Disabled!',
            color=discord.Color.pink()
         )
        else: 
            bass_bands = [
            (0, 0.2), (1, 0.15), (2, 0.1), (3, 0.05), (4, 0.0),
            (5, -0.05), (6, -0.1), (7, -0.1), (8, -0.1), (9, -0.1),
            (10, -0.1), (11, -0.1), (12, -0.1), (13, -0.1), (14, -0.1)
            ]
            eq = Equalizer()
            eq.update(bands=bass_bands)
            await self.player.set_filter(eq)
        
            self.player.bass_enabled = True
            button.style = discord.ButtonStyle.green

            embed = discord.Embed(
             description=f"<:Natsukicheck:1438718749409673246>  | Bass  Enabled!",
             color=discord.Color.pink()
            )
        await interaction.message.edit(view=self)
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @discord.ui.button(label="Boost", style=discord.ButtonStyle.gray)
    async def boost(self, interaction: discord.Interaction, button: discord.ui.Button):
        
        if hasattr(self.player, 'boost_enabled') and self.player.boost_enabled:
            await self.player.clear_filters()
            self.player.boost_enabled=False
            button.style = discord.ButtonStyle.gray
            embed= discord.Embed(
                description=f"<:Natsukicheck:1438718749409673246> | Boost Disabled!",
                color=discord.Color.pink()
            )
        else:
        
            boost_bands = [
              (0, -0.075), (1, 0.125), (2, 0.125), (3, 0.1), (4, 0.1),
              (5, 0.05), (6, 0.075), (7, 0.0), (8, 0.0), (9, 0.0),
              (10, 0.0), (11, 0.0), (12, 0.125), (13, 0.15), (14, 0.05)
            ]

            eq = Equalizer()
            eq.update(bands=boost_bands)
            await self.player.set_filter(eq)
            self.player.boost_enabled=True
            button.style=discord.ButtonStyle.green

            embed = discord.Embed(
              description=f"<:Natsukicheck:1438718749409673246>  | BOOST  Enabled!",
              color=discord.Color.pink()
            )
        await interaction.message.edit(view=self)
        await interaction.response.send_message(embed=embed, ephemeral=True)

class Music(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        
        # Initialize Lavalink
        if not hasattr(bot, 'lavalink'):
            bot.lavalink = lavalink.Client(bot.user.id)
            bot.lavalink.add_node(
                host='23.80.88.110',
                port=6561,
                password='youshallnotpass',
                region='india',
                name='default-node'
            )
            bot.add_listener(bot.lavalink.voice_update_handler, 'on_socket_response')
        
        bot.lavalink.add_event_hook(self.track_hook)
        
    def cog_unload(self):
        self.bot.lavalink._event_hooks.clear()
        
    async def cog_check(self, ctx):
        if isinstance(ctx.channel, discord.DMChannel):
            embed = discord.Embed(
                description=f"<:Natsukino:1438720817776169060> | Music commands connot be used in DMs.",
                color=discord.Color.pink()
            )
            await ctx.send(embed=embed)
            return False
        return True
        
    async def ensure_voice(self, ctx):
        """Ensure bot and user are in voice channel"""
        player = self.bot.lavalink.player_manager.create(ctx.guild.id)
        
        should_connect = ctx.command.name in ('play', 'search')
        
        if not ctx.author.voice or not ctx.author.voice.channel:
            embed = discord.Embed(
                description=f"<:Natsukino:1438720817776169060> | You need to be in a voice channel!",
                color=discord.Color.pink()
            )
            await ctx.send(embed=embed)  
            return False
           
        if not player.is_connected:
            if not should_connect:
                embed=discord.Embed(
                    description=f"<:Natsukino:1438720817776169060> | Bot is not connected to any voice channel!",
                    color=discord.Color.pink()
                )
                await ctx.send(embed=embed)
                return False
            permissions = ctx.author.voice.channel.permissions_for(ctx.me)
            
            if not permissions.connect or not permissions.speak:
                embed = discord.Embed(
                    description=f"<:Natsukino:1438720817776169060> | I need `CONNECT` and `SPEAK` permissions!",
                    color=discord.Color.pink()
                )
                await ctx.send(embed=embed)
                return False
            player.store('channel', ctx.channel.id)
            await ctx.author.voice.channel.connect(cls=LavalinkVoiceClient)
            return True
        else:
            if int(player.channel_id) != ctx.author.voice.channel.id:
                embed=discord.Embed(
                    description=f"<:Natsukino:1438720817776169060> | You need to be in my voice channel!",
                    color=discord.Color.pink()
                )
                await ctx.send(embed=embed)
                return False
            return True
    async def check_empty_vc(self, guild_id):
     """Auto disconnect when VC becomes empty"""
     guild = self.bot.get_guild(guild_id)
     if not guild or not guild.voice_client:
        return

     voice_channel = guild.voice_client.channel
     if not voice_channel:
        return

     # Count humans (no bots)
     humans = [m for m in voice_channel.members if not m.bot]

     if len(humans) == 0:
        player = self.bot.lavalink.player_manager.get(guild_id)
        if player:
            player.queue.clear()
            await player.stop()

        await asyncio.sleep(3)   # small delay for safety

        try:
            await guild.voice_client.disconnect(force=True)
        except:
            pass

        try:
            text_channel_id = player.fetch("channel")
            if text_channel_id:
                text_channel = guild.get_channel(int(text_channel_id))
                await text_channel.send(
                    embed=discord.Embed(
                        description="<a:Anime:1431632348239237201> | **All users left the VC. Disconnecting...**",
                        color=discord.Color.pink()
                    )
                )
        except:
            pass

    async def track_hook(self, event):
        """Lavalink event hooks"""
        if isinstance(event, lavalink.events.QueueEndEvent):
            guild_id = event.player.guild_id
            guild = self.bot.get_guild(guild_id)

            channel_id = event.player.fetch('channel')
            channel = self.bot.get_channel(int(channel_id)) if channel_id else None

            if guild and guild.voice_client and not event.player.queue and event.player.loop == 0:

                if channel:
                    embed=discord.Embed(
                        description=f"<:Natsukicheck:1438718749409673246> | **Song finished Add more songs to continue playing!**",
                        color=discord.Color.pink()
                    )
                    await channel.send(embed=embed)

                await asyncio.sleep(60) 

                if hasattr(event.player, "autoplay_enabled") and event.player.autoplay_enabled:

                    last_track = event.track or event.player.current

                    if last_track:
                        query = f"ytsearch:{last_track.title} {last_track.author} song"

                        results = await event.player.node.get_tracks(query)

                        if results and results.tracks:
                            next_track = results.tracks[0]

                            if event.player.current and next_track.identifier == event.player.current.identifier:
                                if len(results.tracks) > 1:
                                    next_track = results.tracks[1]

                            event.player.add(
                                reqester = event.player.current.requester if event.player.current else 0,
                                track=next_track
                            )
                            await event.player.play()

                            channel_id = event.player.fetch('channel')
                            channel = self.bot.get_channel(int(channel_id))

                            if channel:
                                embed =discord.Embed(
                                    description=f"<:Natsukicheck:1438718749409673246> | **Autoplay started: [{next_track.title}]({next_track.uri}**",
                                    color=discord.Color.pink()
                                )

                                await channel.send(embed=embed)
                            return
                if not event.player.is_playing and not event.player.queue:
                    if channel:
                        embed3 = discord.Embed(
                            description=f"**<:Natsukicheck:1438718749409673246> | Inactivity detected! Disconnecting from the voice channel...**",
                            color=discord.Color.pink()
                        )
                        await channel.send(embed=embed3)
                    await guild.voice_client.disconnect(force=True)
        elif isinstance(event, lavalink.events.TrackStartEvent):
            channel_id = event.player.fetch('channel')
            if not channel_id:
                return
            channel = self.bot.get_channel(int(channel_id))
            if not channel:
                return
            studio_filter = lavalink.filters.Timescale(
                speed=1.0,
                pitch=1.03,
                rate=1.0
            )

            hd_eq = Equalizer()
            hd_eq.update(bands=[
                (0, 0.20), (1, 0.15), (2, 0.10), (3, 0.05), (4, 0),
                (5, -0.05), (6, -0.10), (7, -0.10), (8, -0.05),
                (9, 0.00), (10, 0.10), (11, 0.15), (12, 0.20),
                (13, 0.25), (14, 0.20)
            ])
            await event.player.set_filter(hd_eq)
            await event.player.set_filter(studio_filter)

            def shorten(text: str, limit: int = 25):
                return text if len(text) <= limit else text[:limit] + "..."

            short_title = shorten(event.track.title, 15)
            embed = discord.Embed(
                color=discord.Color.pink()
            )
 
            embed.description = (
                f"**<a:ruby66:1431646044869099600> Now Playing:** [{short_title}]({event.track.uri})\n"
                f"**<a:ruby66:1431646044869099600> Author :** {event.track.author}\n"
                f"**<a:ruby66:1431646044869099600> Duration :** {self.format_time(event.track.duration)}\n"
                f"**<a:ruby66:1431646044869099600> Requester :** <@{event.track.requester}>"
            )
            embed.set_thumbnail(url=f"https://img.youtube.com/vi/{event.track.identifier}/maxresdefault.jpg")
            embed.set_image(
                        url="https://cdn.discordapp.com/attachments/1431849353433055372/1438864874204692510/Lazycoder.png?"
            )
            embed.set_footer(text=f"Requested by {self.bot.get_user(event.track.requester)} • {datetime.datetime.now().strftime('%d/%m/%Y %H:%M')}")
            view = MusicControlView(self.bot, event.player)
            await channel.send(embed=embed, view=view)
    
    def format_time(self, ms):
        """Format milliseconds to readable time"""
        seconds = (ms / 1000) % 60
        minutes = (ms / (1000 * 60)) % 60
        hours = (ms / (1000 * 60 * 60)) % 24
        if hours > 0:
            return f"{int(hours):02d}:{int(minutes):02d}:{int(seconds):02d}"
        return f"{int(minutes):02d}:{int(seconds):02d}"
    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
     if message.author.bot:
        return

     # User message == "join" (case insensitive)
     if message.content.lower() == "join":
        ctx = await self.bot.get_context(message)

        # User VC me hai ya nahi
        if not message.author.voice or not message.author.voice.channel:
            embed = discord.Embed(
                description="<:Natsukino:1438720817776169060> | You must be in a voice channel!",
                color=discord.Color.pink()
            )
            return await message.channel.send(embed=embed)

        # Bot already VC me hai?
        player = self.bot.lavalink.player_manager.create(message.guild.id)

        if player.is_connected:
            embed = discord.Embed(
                description="<:Natsukicheck:1438718749409673246> | I'm already connected!",
                color=discord.Color.pink()
            )
            return await message.channel.send(embed=embed)

        # Connect karo
        channel = message.author.voice.channel
        player.store('channel', message.channel.id)

        await channel.connect(cls=LavalinkVoiceClient)

        embed = discord.Embed(
            description=f"<:Natsukicheck:1438718749409673246> | Joined **{channel.name}**",
            color=discord.Color.pink()
        )
        await message.channel.send(embed=embed)
   
    @commands.command(aliases=['p'])
    async def play(self, ctx, *, query: str):
        """Play a song or add to queue. Supports YouTube, Spotify, SoundCloud links or search terms"""
        if not await self.ensure_voice(ctx):
            return
        player = self.bot.lavalink.player_manager.get(ctx.guild.id)
        
        query = query.strip('<>')

        platform = detect_platform(query)

        if platform != "youtube" and url_rx.match(query):
            resolved = await resolve_track(query)

            if resolved and resolved.get("status") == "success":
                search_query = f"ytsearch:{resolved['title']} {resolved['artist']}"
                results = await player.node.get_tracks(search_query)
            else:
                return await ctx.send("<:Natsukino:1438720817776169060> Could not resolve this link!")
        else:
           if not url_rx.match(query):
              query = f'ytsearch:{query}'
            
           results = await player.node.get_tracks(query)
        
        if not results or not results.tracks:
            embed = discord.Embed(
                description=f"<:Natsukino:1438720817776169060> | No tracks found!",
                color=discord.Color.pink()
            )
            return await ctx.send(embed=embed, delete_after=5)
            
        embed = discord.Embed(color=discord.Color.pink())
        
        if results.load_type == 'PLAYLIST_LOADED':
            tracks = results.tracks
            for track in tracks:
                player.add(requester=ctx.author.id, track=track)
            embed.title = 'Playlist Added to Queue'
            embed.description = f'{results.playlist_info.name} - {len(tracks)} tracks'
        else:
            track = results.tracks[0]
            embed.description = f'<:Natsukicheck:1438718749409673246> **Track Added to Queue:[{track.title}]({track.uri})**'
            player.add(requester=ctx.author.id, track=track)
            
        await ctx.send(embed=embed)
        
        if not player.is_playing:
            await player.play()
            
    @commands.command(aliases=['q'])
    async def queue(self, ctx, page: int = 1):
        """Show the current queue. Use page numbers for long queues"""
        player = self.bot.lavalink.player_manager.get(ctx.guild.id)
        
        if not player.queue:
            embed = discord.Embed(
                description=f"<a:ruby66:1431646044869099600> | Queue is empty!",
                color=discord.Color.pink()
            )
            return await ctx.send(embed=embed, delete_after=5)
            
        items_per_page = 10
        pages = (len(player.queue) + items_per_page - 1) // items_per_page
        
        if page < 1 or page > pages:
            embed= discord.Embed(
                description=f"<:Natsukino:1438720817776169060> | Invalid page! Available pages: 1-{pages}",
                color=discord.Color.pink()
            )
            return await ctx.send(embed=embed)
            
        start = (page - 1) * items_per_page
        end = start + items_per_page
        
        queue_list = ''
        for i, track in enumerate(player.queue[start:end], start=start):
            queue_list += f'`{i + 1}.` **[{track.title}]({track.uri})** - {self.format_time(track.duration)}\n'
            
        embed = discord.Embed(
            title=f'<a:ruby66:1431646044869099600> | Queue - Page {page}/{pages}',
            description=queue_list,
            color=discord.Color.light_gray()
        )
        
        if player.current:
            embed.add_field(
                name="<a:Anime:1431632348239237201> Now Playing",
                value=f'**[{player.current.title}]({player.current.uri})**',
                inline=False
            )
            
        embed.set_footer(text=f'Total tracks: {len(player.queue)}')
        await ctx.send(embed=embed)
        
    @commands.command(aliases=['np', 'current'])
    async def nowplaying(self, ctx):
        """Show currently playing track with progress bar"""
        player = self.bot.lavalink.player_manager.get(ctx.guild.id)
        
        if not player.current:
            embed = discord.Embed(
                description=f"<a:ruby66:1431646044869099600> | Nothing is playing....",
                color=discord.Color.pink()
            )
            return await ctx.send(embed=embed)
        
        embed = discord.Embed(
            title="Now Playing...",
            description=f"**[{player.current.title}]({player.current.uri})**",
            color=discord.Color.pink()
        )
        embed.add_field(name="Author", value=player.current.author, inline=True)
        embed.add_field(name="Requester", value=f"<@{player.current.requester}>", inline=True)
        embed.set_thumbnail(url=f"https://img.youtube.com/vi/{player.current.identifier}/maxresdefault.jpg")
        
        await ctx.send(embed=embed)
        
    @commands.command(aliases=['resume'])
    async def pause(self, ctx):
        """Pause or resume the current track"""
        await self.ensure_voice(ctx)
        player = self.bot.lavalink.player_manager.get(ctx.guild.id)
        
        if not player.is_playing:
            embed = discord.Embed(
                description=f"<:Natsukino:1438720817776169060> | Nothing is playing....",
                color=discord.Color.pink()
            )
            return await ctx.send(embed=embed, delete_after=5)
            
        if player.paused:
            await player.set_pause(False)
            embed = discord.Embed(
                description=f"<:Natsukicheck:1438718749409673246> | Song Resumed...",
                color=discord.Color.pink()
            )
            return await ctx.send(embed=embed)
        else:
            await player.set_pause(True)
            embed = discord.Embed(
                description=f"<:Natsukicheck:1438718749409673246> | Song Paused...",
                color=discord.Color.pink()
            )
            return await ctx.send(embed=embed)
            
    @commands.command()
    async def skip(self, ctx):
        """Skip the current track"""
        await self.ensure_voice(ctx)
        player = self.bot.lavalink.player_manager.get(ctx.guild.id)
        
        if not player.is_playing:
            embed = discord.Embed(
                description=f"<a:ruby66:1431646044869099600> | Nothing is Playing..",
                color=discord.Color.pink()
            )
            return await ctx.send(embed=embed, delete_after=5)
            
        await player.skip()
        embed=discord.Embed(
            description=f"<:Natsukicheck:1438718749409673246> | Song skipeed!",
            color=discord.Color.pink()
        )
        await ctx.send(embed=embed)
        
    @commands.command()
    async def stop(self, ctx):
        """Stop playback and clear the queue"""
        await self.ensure_voice(ctx)
        player = self.bot.lavalink.player_manager.get(ctx.guild.id)
        
        player.queue.clear()
        await player.stop()
        embed=discord.Embed(
            description=f"<:Natsukicheck:1438718749409673246> | Song Stopped and queue cleared!",
            color=discord.Color.pink()
        )
        await ctx.send(embed=embed)
        
    @commands.command(aliases=['vol'])
    async def volume(self, ctx, volume: int = None):
        """Set or view the volume (0-200)"""
        await self.ensure_voice(ctx)
        player = self.bot.lavalink.player_manager.get(ctx.guild.id)
        
        if volume is None:
            embed=discord.Embed(
                description=f"<a:ruby66:1431646044869099600> | Current Volume: **{player.volume}%**",
                color=discord.Color.pink()
            )
            return await ctx.send(embed=embed, delete_after=5)
            
        if volume < 0 or volume > 200:
            embed=discord.Embed(
                description=f"<:Natsukino:1438720817776169060> | Volume must be between 0 and 200!",
                color=discord.Color.pink()
            )
            return await ctx.send(embed=embed, delete_after=5)
            
        await player.set_volume(volume)
        embed=discord.Embed(
            description=f"<:Natsukicheck:1438718749409673246> | Volume set to **{volume}%**",
            color=discord.Color.pink()
        )
        await ctx.send(embed=embed)
        
    @commands.command()
    async def shuffle(self, ctx):
        """Shuffle the queue"""
        await self.ensure_voice(ctx)
        player = self.bot.lavalink.player_manager.get(ctx.guild.id)
        
        if not player.queue:
            embed=discord.Embed(
                description=f"<:Natsukino:1438720817776169060> | Add song to queue for shuffle!",
                color=discord.Color.pink()
            )
            return await ctx.send(embed=embed, delete_after=5)
            
        player.shuffle = not player.shuffle
        embed=discord.Embed(
            description=f'<:Natsukicheck:1438718749409673246> | Shuffle: **{"On" if player.shuffle else "Off"}**',
            color=discord.Color.pink()
        )
        await ctx.send(embed=embed)
        
    @commands.command(aliases=['loop'])
    async def repeat(self, ctx, mode: str = None):
        """Toggle repeat mode: off, track, queue"""
        await self.ensure_voice(ctx)
        player = self.bot.lavalink.player_manager.get(ctx.guild.id)
        
        if mode is None:
            modes = {0: 'OFF', 1: 'TRACK', 2: 'QUEUE'}
            embed=discord.Embed(
                description=f'<a:ruby66:1431646044869099600> | Current repeat mode: **{modes.get(player.repeat, "Off")}**',
                color=discord.Color.pink()
            )
            return await ctx.send(embed=embed, delete_after=5)
            
        mode = mode.lower()
        if mode in ['off', '0']:
            player.repeat = 0
            embed=discord.Embed(
                description=f"<:Natsukicheck:1438718749409673246> | Repeat: **Off**",
                color=discord.Color.pink()
            )
            await ctx.send(embed=embed)
        elif mode in ['track', 'song', '1']:
            player.repeat = 1
            embed=discord.Embed(
                description=f"<a:ruby66:1431646044869099600> | Repeat: **TRACK**",
                color=discord.Color.pink()
            )
            await ctx.send(embed=embed)
        elif mode in ['queue', 'all', '2']:
            player.repeat = 2
            embed=discord.Embed(
                description=f"<:Natsukicheck:1438718749409673246> | Repeat: **QUEUE**",
                color=discord.Color.pink()
            )
            await ctx.send(embed=embed)
        else:
            embed=discord.Embed(
                description=f"<:Natsukino:1438720817776169060> | Invalid mode! Use: `off`, `track`, or `queue` ",
                color=discord.Color.pink()
            )
            await ctx.send(embed=embed, delete_after=5)
            
    @commands.command(aliases=['dc', 'leave'])
    async def disconnect(self, ctx):
        """Disconnect from voice channel"""
        await self.ensure_voice(ctx)
        player = self.bot.lavalink.player_manager.get(ctx.guild.id)
        
        player.queue.clear()
        await player.stop()
        await ctx.voice_client.disconnect(force=True)
        embed=discord.Embed(
            description=f"<:Natsukicheck:1438718749409673246> | Disconnected!",
            color=discord.Color.pink()
        )
        await ctx.send(embed=embed)
        
    @commands.command()
    async def seek(self, ctx, seconds: int):
        """Seek to a position in the current track (in seconds)"""
        await self.ensure_voice(ctx)
        player = self.bot.lavalink.player_manager.get(ctx.guild.id)
        
        if not player.is_playing:
            embed=discord.Embed(
                description=f"<:Natsukino:1438720817776169060> | Nothing is playing..",
                color=discord.Color.pink()
            )
            return await ctx.send(embed=embed)
            
        track_time = player.current.duration
        if seconds * 1000 > track_time:
            embed=discord.Embed(
                description=f"<:Natsukino:1438720817776169060> | Track is only {self.format_time(track_time)} long!",
                color=discord.Color.pink()
            )
            return await ctx.send(embed=embed)
            
        await player.seek(seconds * 1000)
        embed=discord.Embed(
            description=f"<:Natsukicheck:1438718749409673246> | Seeked to **{self.format_time(seconds * 1000)}**",
            color=discord.Color.pink()
        )
        await ctx.send(embed=embed)
        
    @commands.command()
    async def remove(self, ctx, index: int):
        """Remove a track from the queue by index"""
        await self.ensure_voice(ctx)
        player = self.bot.lavalink.player_manager.get(ctx.guild.id)
        
        if not player.queue:
            embed=discord.Embed(
                description=f"<:Natsukino:1438720817776169060> | Queue is empty!",
                color=discord.Color.pink()
            )
            return await ctx.send(embed=embed)
            
        if index < 1 or index > len(player.queue):
            embed=discord.Embed(
                description=f"<:Natsukino:1438720817776169060> | Invalid index! Queue has {len(player.queue)} tracks.",
                color=discord.Color.pink()
            )
            return await ctx.send(embed=embed)
            
        removed = player.queue.pop(index - 1)
        embed=discord.Embed(
            description=f"<:Natsukicheck:1438718749409673246> | Removed **{removed.title}** from queue!",
            color=discord.Color.pink()
        )
        await ctx.send(embed=embed, delete_after=5)
        
    @commands.command()
    async def clear(self, ctx):
        """Clear the entire queue"""
        await self.ensure_voice(ctx)
        player = self.bot.lavalink.player_manager.get(ctx.guild.id)
        
        if not player.queue:
            embed=discord.Embed(
                description=f"<:Natsukino:1438720817776169060> | Queue is already empty!",
                color=discord.Color.pink()
            )
            return await ctx.send(embed=embed, delete_after=5)
            
        player.queue.clear()
        embed=discord.Embed(
            description=f"<:Natsukicheck:1438718749409673246> | Queue cleared!",
            color=discord.Color.pink()
        )
        await ctx.send(embed=embed, delete_after=5)
    @commands.command()
    async def studio(self, ctx):
     await self.ensure_voice(ctx)
     player = self.bot.lavalink.player_manager.get(ctx.guild.id)

    # Studio High Quality filter
     filter = lavalink.filters.Timescale(
        speed=1.0,
        pitch=1.03, 
        rate=1.0
     )

     eq = Equalizer()
     eq.update(bands=[
        (0, 0.20), (1, 0.15), (2, 0.10), (3, 0.05), (4, 0),
        (5, -0.05), (6, -0.10), (7, -0.10), (8, -0.05),
        (9, 0.00), (10, 0.10), (11, 0.15), (12, 0.20), 
        (13, 0.25), (14, 0.20)
     ])

     await player.set_filter(eq)
     await player.set_filter(filter)

     embed = discord.Embed(
         description="<:Natsukicheck:1438718749409673246> | **Studio Mode Enabled – HQ Sound Activated!**",
        color=discord.Color.pink()
     )
     await ctx.send(embed=embed)    

    @commands.command(aliases=['eq'])
    async def equalizer(self, ctx, preset: str = None):
        """Apply equalizer presets: flat, boost, metal, piano, bass, or custom values"""
        await self.ensure_voice(ctx)
        player = self.bot.lavalink.player_manager.get(ctx.guild.id)
        
        presets = {
            'flat': [(0, 0.0)] * 15,
            'boost': [(0, -0.075), (1, 0.125), (2, 0.125), (3, 0.1), (4, 0.1), (5, 0.05), (6, 0.075), (7, 0.0), (8, 0.0), (9, 0.0), (10, 0.0), (11, 0.0), (12, 0.125), (13, 0.15), (14, 0.05)],
            'metal': [(0, 0.0), (1, 0.1), (2, 0.1), (3, 0.15), (4, 0.13), (5, 0.1), (6, 0.0), (7, 0.125), (8, 0.175), (9, 0.175), (10, 0.125), (11, 0.125), (12, 0.1), (13, 0.075), (14, 0.0)],
            'piano': [(0, -0.25), (1, -0.25), (2, -0.125), (3, 0.0), (4, 0.25), (5, 0.25), (6, 0.0), (7, -0.25), (8, -0.25), (9, 0.0), (10, 0.0), (11, 0.5), (12, 0.25), (13, -0.025)],
            'bass': [(0, 0.2), (1, 0.15), (2, 0.1), (3, 0.05), (4, 0.0), (5, -0.05), (6, -0.1), (7, -0.1), (8, -0.1), (9, -0.1), (10, -0.1), (11, -0.1), (12, -0.1), (13, -0.1), (14, -0.1)]
        }
        available = ", ".join(presets.keys())

        if preset is None:
            embed=discord.Embed(
                description=f"<a:ruby66:1431646044869099600> | Available presets: `{available}`",
                color=discord.Color.pink()
            )
            return await ctx.send(embed=embed)
            
        if preset.lower() not in presets:
            embed=discord.Embed(
                description=f"<a:ruby66:1431646044869099600> | Available presets: `{available}`",
                color=discord.Color.pink()
            )
            return await ctx.send(embed=embed)
            
        eq = Equalizer()
        eq.update(bands=presets[preset.lower()])
        await player.set_filter(eq)
        embed=discord.Embed(
            description=f"<:Natsukicheck:1438718749409673246> | Equalizer set to **{preset.upper()}**",
            color=discord.Color.pink()
        )
        await ctx.send(embed=embed)
        
    @commands.command()
    async def bassboost(self, ctx, level: int = 0):
        """Apply bass boost (0-5, 0 to disable)"""
        await self.ensure_voice(ctx)
        player = self.bot.lavalink.player_manager.get(ctx.guild.id)
        
        if level < 0 or level > 5:
            embed=discord.Embed(
                description=f"<:Natsukino:1438720817776169060> | Bass boost level must be between 0 and 5!",
                color=discord.Color.pink()
            )
            return await ctx.send(embed=embed)
            
        if level == 0:
            await player.remove_filter('equalizer')
            embed=discord.Embed(
                description=f"<:Natsukicheck:1438718749409673246> | Bass boost disabled!",
                color=discord.Color.pink()
            )
            return await ctx.send(embed=embed, delete_after=5)
            
        gain = level / 10
        bands = [(0, gain), (1, gain), (2, gain / 2), (3, gain / 4)]
        
        eq = Equalizer()
        eq.update(bands=bands)
        await player.set_filter(eq)
        embed=discord.Embed(
            description=f"<:Natsukicheck:1438718749409673246> | Bass boost set to **Level {level}**",
            color=discord.Color.pink()
        )
        await ctx.send(embed=embed)
        
    @commands.command()
    async def nightcore(self, ctx):
        """Toggle nightcore effect"""
        await self.ensure_voice(ctx)
        player = self.bot.lavalink.player_manager.get(ctx.guild.id)
        
        if hasattr(player, 'nightcore') and player.nightcore:
            await player.set_filter(lavalink.filters.Timescale(speed=1.0, pitch=1.0, rate=1.0))
            player.nightcore = False
            embed=discord.Embed(
                description=f"🌙 Nightcore: **OFF**",
                color=discord.Color.pink()
            )
            await ctx.send(embed=embed)
        else:
            await player.set_filter(lavalink.filters.Timescale(speed=1.2, pitch=1.2, rate=1.0))
            player.nightcore = True
            embed=discord.Embed(
                description=f"🌙 Nightcore: **ON**",
                color=discord.Color.pink()
            )
            await ctx.send(embed=embed)
            
    @commands.command()
    async def speed(self, ctx, speed: float = 1.0):
        """Change playback speed (0.5-2.0)"""
        await self.ensure_voice(ctx)
        player = self.bot.lavalink.player_manager.get(ctx.guild.id)
        
        if speed < 0.5 or speed > 2.0:
            embed=discord.Embed(
                description=f"<:Natsukino:1438720817776169060> | Speed must be between 0.5 and 2.0!",
                color=discord.Color.pink()
            )
            return await ctx.send(embed=embed)
            
        await player.set_filter(lavalink.filters.Timescale(speed=speed))
        embed=discord.Embed(
            description=f"⚡ Speed set to **{speed}x**",
            color=discord.Color.pink()
        )
        await ctx.send(embed=embed)
        
    @commands.command()
    async def search(self, ctx, *, query: str):
        """Search for tracks and choose from results"""
        await self.ensure_voice(ctx)
        player = self.bot.lavalink.player_manager.get(ctx.guild.id)
        
        results = await player.node.get_tracks(f'ytsearch:{query}')
        
        if not results or not results.tracks:
            embed=discord.Embed(
                description=f"<:Natsukino:1438720817776169060> | No results found!",
                color=discord.Color.pink()
            )
            return await ctx.send(embed=embed)
            
        tracks = results.tracks[:10]
        
        embed = discord.Embed(
            title="<a:loading_gif:1431634907146485970> Search Results",
            description="\n".join(f"`{i+1}.` **{t.title}** - {self.format_time(t.duration)}" for i, t in enumerate(tracks)),
            color=discord.Color.pink()
        )
        embed.set_footer(text="Type a number (1-10) to select, or 'cancel' to cancel")
        
        await ctx.send(embed=embed)
        
        def check(m):
            return m.author == ctx.author and m.channel == ctx.channel
            
        try:
            msg = await self.bot.wait_for('message', timeout=30.0, check=check)
            
            if msg.content.lower() == 'cancel':
                embed=discord.Embed(
                    description=f"<:Natsukino:1438720817776169060> | Cancelled!",
                    color=discord.Color.pink()
                )
                return await ctx.send(embed=embed)
                
            index = int(msg.content) - 1
            
            if index < 0 or index >= len(tracks):
                embed=discord.Embed(
                    description=f"<:Natsukino:1438720817776169060> | Invalid selection!",
                    color=discord.Color.pink()
                )
                return await ctx.send(embed=embed)
                
            track = tracks[index]
            player.add(requester=ctx.author.id, track=track)
            
            embed = discord.Embed(
                title='<:Natsukicheck:1438718749409673246> Track Added to Queue',
                description=f'**[{track.title}]({track.uri})**',
                color=discord.Color.pink()
            )
            await ctx.send(embed=embed)
            
            if not player.is_playing:
                await player.play()
                
        except asyncio.TimeoutError:
            embed=discord.Embed(
                description=f"<:Natsukino:1438720817776169060> | Search timed out!",
                color=discord.Color.pink()
            )
            await ctx.send(embed=embed)
        except ValueError:
            embed=discord.Embed(
                description=f"<:Natsukino:1438720817776169060> | Invalid input!",
                color=discord.Color.pink()
            )
            await ctx.send(embed=embed)
            
    @commands.command()
    async def lyrics(self, ctx, *, song: str = None):
        """Get lyrics for current song or specified song"""
        player = self.bot.lavalink.player_manager.get(ctx.guild.id)
        
        if song is None:
            if not player.current:
                embed=discord.Embed(
                    description=f"<:Natsukino:1438720817776169060> | Nothing is playing and no song specified!",
                    color=discord.Color.pink()
                )
                return await ctx.send(embed=embed)
            song = player.current.title
            embed = discord.Embed(
                description=f"<a:loading_gif:1431634907146485970> Searching lyrics for: **{song}**",
                color=discord.Color.pink()
            )
            
        await ctx.send(embed=embed)
        
    @commands.command()
    async def filter(self, ctx, filter_name: str = None):
        """Apply audio filters: 8d, vaporwave, tremolo, vibrato, rotation"""
        await self.ensure_voice(ctx)
        player = self.bot.lavalink.player_manager.get(ctx.guild.id)
        
        filters = {
            '8d': lavalink.filters.Rotation(rotation_hz=0.2),
            'vaporwave': lavalink.filters.Timescale(pitch=0.9, speed=0.9),
            'tremolo': lavalink.filters.Tremolo(frequency=5.0, depth=0.5),
            'vibrato': lavalink.filters.Vibrato(frequency=5.0, depth=0.5),
            'rotation': lavalink.filters.Rotation(rotation_hz=0.1)
        }
        available_filters = ", ".join(filters.keys())

        if filter_name is None:
            embed=discord.Embed(
                description=(f"<a:ruby66:1431646044869099600> | Available filters: "
                f"`{available_filters}`\nUse `clear` to remove"),
                color=discord.Color.pink()
            )
            return await ctx.send(embed=embed)
            
        if filter_name.lower() == 'clear':
            await player.clear_filters()
            embed=discord.Embed(
                description=f"<:Natsukicheck:1438718749409673246> | All filters cleared!",
                color=discord.Color.pink()
            )
            return await ctx.send(embed=embed)
            
        if filter_name.lower() not in filters:
            embed=discord.Embed(
                description=(
                f"<:Natsukino:1438720817776169060> | Invalid filter! "
                f"Available: `{available_filters}`"
                ),
                color=discord.Color.pink()
            )
            return await ctx.send(embed=embed)
            
        await player.set_filter(filters[filter_name.lower()])
        embed=discord.Embed(
            description=f"<:Natsukicheck:1438718749409673246> | Applied **{filter_name.upper()}** filter",
            color=discord.Color.pink()
        )
        await ctx.send(embed=embed)
        
    @commands.command()
    async def move(self, ctx, from_pos: int, to_pos: int):
        """Move a track in the queue"""
        await self.ensure_voice(ctx)
        player = self.bot.lavalink.player_manager.get(ctx.guild.id)
        
        if not player.queue:
            embed=discord.Embed(
                description=f"<:Natsukino:1438720817776169060> | Queue is empty!",
                color=discord.Color.pink()
            )
            return await ctx.send(embed=embed)
            
        if from_pos < 1 or from_pos > len(player.queue) or to_pos < 1 or to_pos > len(player.queue):
            embed=discord.Embed(
                description=f"<:Natsukino:1438720817776169060> | Invalid positions! Queue has {len(player.queue)} tracks.",
                color=discord.Color.pink()
            )
            return await ctx.send(embed=embed)
            
        track = player.queue.pop(from_pos - 1)
        player.queue.insert(to_pos - 1, track)
        embed=discord.Embed(
            description=f"<:Natsukicheck:1438718749409673246> | Moved **{track.title}** from position {from_pos} to {to_pos}",
            color=discord.Color.pink()
        )
        await ctx.send(embed=embed)

async def setup(bot):
    await bot.add_cog(Music(bot))