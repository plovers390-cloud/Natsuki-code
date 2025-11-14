import discord
from discord.ext import commands
import asyncio
from datetime import datetime
from typing import Optional
import json

from utils.models.customutils import TicketManager
from utils.config import Config
from utils.emotes import Emotes
from datetime import datetime

class TicketView(discord.ui.View):
    """Persistent view for ticket panel"""
    def __init__(self):
        super().__init__(timeout=None)
    
    @discord.ui.button(
        label="Create Ticket",
        style=discord.ButtonStyle.gray,
        custom_id="ticket:create",
    )
    async def create_ticket(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        
        # Check if user already has an open ticket
        existing = await TicketManager.get_user_ticket(interaction.guild.id, interaction.user.id)
        if existing:
            channel = interaction.guild.get_channel(existing['channel_id'])
            if channel:
                embed = discord.Embed(
                    description=f"<a:ruby66:1431646044869099600> | You already have an open ticket: {channel.mention}",
                    color=discord.Color.red(),
                )
                await interaction.followup.send(embed=embed, ephemeral=True)
                return
        
        # Auto-create category if not exists
        category = discord.utils.get(interaction.guild.categories, name="Tickets")
        if not category:
            category = await interaction.guild.create_category(
                name="Tickets",
                position=0
            )
        
        # Generate ticket number
        ticket_count = await TicketManager.get_ticket_count(interaction.guild.id)
        ticket_num = ticket_count + 1
        
        # Create channel with proper permissions
        overwrites = {
            interaction.guild.default_role: discord.PermissionOverwrite(view_channel=False),
            interaction.user: discord.PermissionOverwrite(
                view_channel=True,
                send_messages=True,
                attach_files=True,
                embed_links=True,
                read_message_history=True
            ),
            interaction.guild.me: discord.PermissionOverwrite(
                view_channel=True,
                send_messages=True,
                manage_channels=True,
                manage_messages=True
            )
        }
        
        # Add support roles if configured
        if hasattr(Config, 'SUPPORT_ROLE_IDS') and Config.SUPPORT_ROLE_IDS:
            for role_id in Config.SUPPORT_ROLE_IDS:
                role = interaction.guild.get_role(role_id)
                if role:
                    overwrites[role] = discord.PermissionOverwrite(
                        view_channel=True,
                        send_messages=True,
                        attach_files=True,
                        embed_links=True,
                        read_message_history=True
                    )
        
        channel = await category.create_text_channel(
            name=f"{interaction.user.name.lower().replace(' ', '-')}-ticket-{ticket_num:04d}",
            overwrites=overwrites,
            topic=f"Ticket created by {interaction.user} ({interaction.user.id})"
        )
        
        # Save to database
        await TicketManager.create_ticket(
            guild_id=interaction.guild.id,
            user_id=interaction.user.id,
            channel_id=channel.id,
            ticket_number=ticket_num
        )
        
        # Send ticket embed
        embed = discord.Embed(
            title=f"**Ticket Opened**",
            description=f"Our staff will assist you shortly!",
            color=discord.Color.light_grey(),
            timestamp=datetime.utcnow()
        )
        embed.set_footer(text=f"Created by {interaction.user}", icon_url=interaction.client.user.display_avatar.url)
        
        control_view = TicketControlView()
        await channel.send(content=interaction.user.mention, embed=embed, view=control_view)
        
        embed = discord.Embed(
            description=f"<a:Verify:1430158875608481833> | Ticket Created {channel.mention}",
            color=discord.Color.light_grey()
        )
        await interaction.followup.send(embed=embed, ephemeral=True)

class TicketControlView(discord.ui.View):
    """Control panel for ticket management"""
    def __init__(self):
        super().__init__(timeout=None)
    
    @discord.ui.button(
        label="Close",
        style=discord.ButtonStyle.red,
        custom_id="ticket:close",
        emoji="🔒"
    )
    async def close_ticket(self, interaction: discord.Interaction, button: discord.ui.Button):
        ticket = await TicketManager.get_ticket_by_channel(interaction.channel.id)
        if not ticket:
            await interaction.response.send_message(
                f"{Emotes.ERROR} This is not a valid ticket channel!",
                ephemeral=True
            )
            return
        
        # Check permissions
        is_support = False
        if hasattr(Config, 'SUPPORT_ROLE_IDS') and Config.SUPPORT_ROLE_IDS:
            is_support = any(role.id in Config.SUPPORT_ROLE_IDS for role in interaction.user.roles)
        
        if interaction.user.id != ticket['user_id'] and not is_support and not interaction.user.guild_permissions.administrator:
            embed = discord.Embed(
                description="<a:ruby66:1431646044869099600> | Only the ticket creator or support staff can close this ticket!",
                color=discord.Color.red()
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return
        
        close_view = CloseConfirmView()
        embed = discord.Embed(
            description="<a:ruby66:1431646044869099600> | Confirm ticket closure?",
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed, view=close_view, ephemeral=True)
    
    @discord.ui.button(
        label="Claim",
        emoji="<a:ruby66:1431646044869099600>",
        style=discord.ButtonStyle.grey,
        custom_id="ticket:claim",
    )
    async def claim_ticket(self, interaction: discord.Interaction, button: discord.ui.Button, claimed: bool = False):
        is_support = False
        if hasattr(Config, 'SUPPORT_ROLE_IDS') and Config.SUPPORT_ROLE_IDS:
            is_support = any(role.id in Config.SUPPORT_ROLE_IDS for role in interaction.user.roles)
        
        if not is_support and not interaction.user.guild_permissions.administrator:
            embed = discord.Embed(
                 description=f"<a:Verify:1430158875608481833> | Only support staff can claim tickets!",
                 color=discord.Color.red()
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return
        ticket = await TicketManager.get_ticket_by_channel(interaction.channel.id)
        if not ticket:
            await interaction.response.send_message(
                f"{Emotes.ERROR} This is not a valid ticket channel!",
                ephemeral=True
            )
            return
        
        if ticket.get('claimed_by'):
            embed = discord.Embed(
                description=f"<a:Verify:1430158875608481833> | This ticket is already claimed by <@{ticket['claimed_by']}>!",
                color=discord.Color.red(),
                timestamp=datetime.utcnow()
            )
            embed.set_footer(
                text=f"Requested by {interaction.user.name}",
                icon_url=interaction.user.display_avatar.url
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return
            
        await TicketManager.claim_ticket(interaction.channel.id, interaction.user.id)
        
        # Update the original message to disable claim button
        await interaction.response.defer()
        message = await interaction.channel.fetch_message(interaction.message.id)
        new_view = TicketControlView()
        new_view.claim_ticket.disabled = True
        new_view.claim_ticket.label = "Claimed"
        await message.edit(view=new_view)
        
        embed = discord.Embed(
            description=f"<a:Verify:1430158875608481833> | {interaction.user.mention} has claimed this ticket!",
            color=discord.Color.green(),
            timestamp=datetime.utcnow()
        )
        await interaction.followup.send(embed=embed)
        
        # Update the ticket panel embed to show claimed by
        messages = [m async for m in interaction.channel.history(limit=5)]
        for msg in messages:
            if msg.embeds and "Ticket Opened" in msg.embeds[0].title:
                old_embed = msg.embeds[0]
                new_embed = discord.Embed(
                    title=old_embed.title,
                    description=f"{old_embed.description}\n\n**Claimed by:** {interaction.user.mention}",
                    color=old_embed.color,
                    timestamp=old_embed.timestamp
                )
                new_embed.set_footer(text=old_embed.footer.text if old_embed.footer else "")
                await msg.edit(embed=new_embed)
                break

class CloseConfirmView(discord.ui.View):
    """Confirmation view for closing ticket"""
    def __init__(self):
        super().__init__(timeout=60)
    
    @discord.ui.button(label="Confirm", style=discord.ButtonStyle.red, custom_id="close:confirm")
    async def confirm_close(self, interaction: discord.Interaction, button: discord.ui.Button):
        ticket = await TicketManager.get_ticket_by_channel(interaction.channel.id)
        
        embed = discord.Embed(
            description="<a:ruby66:1431646044869099600> | Closing in 2 sec...",
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        await asyncio.sleep(2)
        
        # Update database
        await TicketManager.close_ticket(interaction.channel.id, interaction.user.id)
        
        # Rename channel
        channel = interaction.channel
        old_name = channel.name
        new_name = old_name.replace("-ticket-", "-closed-")
        await channel.edit(name=f"closed-{new_name}")
        
        # Send to log channel if configured
        if hasattr(Config, 'TICKET_LOG_CHANNEL_ID') and Config.TICKET_LOG_CHANNEL_ID:
            log_channel = interaction.guild.get_channel(Config.TICKET_LOG_CHANNEL_ID)
            if log_channel:
                embed = discord.Embed(
                    title=f"Ticket Closed",
                    description=f"⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯\n"
                               f"**  • Ticket:** #{ticket['ticket_number']:04d}\n"
                               f"**  • Creator:** <@{ticket['user_id']}>\n"
                               f"**  • Closed by:** {interaction.user.mention}",
                    color=discord.Color.light_grey(),
                    timestamp=datetime.utcnow()
                )
                await log_channel.send(embed=embed)
        
        # Send closed embed with buttons
        close_embed = discord.Embed(
            title="Ticket Closed",
            description=f"Closed by {interaction.user.mention}",
            color=discord.Color.red(),
            timestamp=datetime.utcnow()
        )
        close_embed.set_footer(text=f"Time: {datetime.now().strftime('%I:%M %p')}")
        
        close_view = ClosedTicketView()
        await interaction.channel.send(embed=close_embed, view=close_view)
    
    @discord.ui.button(label="Cancel", style=discord.ButtonStyle.grey, custom_id="close:cancel")
    async def cancel_close(self, interaction: discord.Interaction, button: discord.ui.Button):
        embed = discord.Embed(
            description="<a:ruby66:1431646044869099600> | Ticket closure cancelled!",
            color=discord.Color.green()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)

class ClosedTicketView(discord.ui.View):
    """View for closed ticket options"""
    def __init__(self):
        super().__init__(timeout=None)
    
    @discord.ui.button(label="Transcript", style=discord.ButtonStyle.blurple, custom_id="ticket:transcript")
    async def transcript(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        
        try:
            messages = [m async for m in interaction.channel.history(limit=None, oldest_first=True)]
            
            if not messages:
                embed = discord.Embed(
                    description="<a:ruby66:1431646044869099600> | No messages to transcript!",
                    color=discord.Color.red()
                )
                await interaction.followup.send(embed=embed, ephemeral=True)
                return
            
            # Create transcript text
            transcript_text = f"{'='*80}\n"
            transcript_text += f"TICKET TRANSCRIPT\n"
            transcript_text += f"Channel: {interaction.channel.name}\n"
            transcript_text += f"Total Messages: {len(messages)}\n"
            transcript_text += f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
            transcript_text += f"{'='*80}\n\n"
            
            for msg in messages:
                timestamp = msg.created_at.strftime('%Y-%m-%d %H:%M:%S')
                author = msg.author.name if msg.author else "Unknown"
                content = msg.content or "[No content]"
                
                transcript_text += f"[{timestamp}] {author}: {content}\n"
                
                if msg.attachments:
                    for attachment in msg.attachments:
                        transcript_text += f"  └─ [Attachment: {attachment.filename}]\n"
                
                if msg.embeds:
                    transcript_text += f"  └─ [Embed Message]\n"
            
            transcript_text += f"\n{'='*80}\n"
            transcript_text += f"END OF TRANSCRIPT\n"
            transcript_text += f"{'='*80}"
            
            # Save to file
            filename = f"transcript-{interaction.channel.name}-{datetime.now().strftime('%Y%m%d-%H%M%S')}.txt"
            
            # Create file object
            transcript_file = discord.File(
                fp=__import__('io').BytesIO(transcript_text.encode('utf-8')),
                filename=filename
            )
            
            embed = discord.Embed(
                title="Ticket Transcript",
                description=f"<a:Verify:1430158875608481833> | Transcript generated successfully!",
                color=discord.Color.blue(),
                timestamp=datetime.utcnow()
            )
            embed.add_field(name="Total Messages", value=len(messages), inline=True)
            embed.add_field(name="Channel", value=interaction.channel.mention, inline=True)
            
            await interaction.followup.send(embed=embed, file=transcript_file, ephemeral=True)
        
        except Exception as e:
            embed = discord.Embed(
                description=f"<a:ruby66:1431646044869099600> | Error generating transcript: {str(e)}",
                color=discord.Color.red()
            )
            await interaction.followup.send(embed=embed, ephemeral=True)
    
    @discord.ui.button(label="Delete", style=discord.ButtonStyle.red, custom_id="ticket:delete")
    async def delete_ticket(self, interaction: discord.Interaction, button: discord.ui.Button):
        embed = discord.Embed(
            description="<a:ruby66:1431646044869099600> | Deleting ticket in 3 seconds...",
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        await asyncio.sleep(3)
        await interaction.channel.delete(reason=f"Ticket deleted by {interaction.user}")

class Ticket(commands.Cog):
    """Advanced ticket system with prefix commands"""
    
    def __init__(self, bot: commands.Bot):
        self.bot = bot
    
    async def cog_load(self):
        """Called when the cog is loaded"""
        # Initialize database
        await TicketManager.init_db()
        
        # Add persistent views
        self.bot.add_view(TicketView())
        self.bot.add_view(TicketControlView())
        self.bot.add_view(ClosedTicketView())
        
        print(f"{Emotes.SUCCESS} Ticket system loaded and persistent views registered!")
    
    @commands.group(name="ticket", invoke_without_command=True)
    async def ticket(self, ctx):
        """Ticket system commands"""
        if ctx.invoked_subcommand is None:
            embed = discord.Embed(
                       title="Ticket System Commands",
                       color=discord.Color.light_gray()
                       )

            embed.description = (
                                f"⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯\n"
                                f" • {ctx.prefix}ticket create - Create a new ticket\n"
                                f" • {ctx.prefix}ticket close - Close current ticket\n"
                                f" • {ctx.prefix}ticket setup - Setup ticket panel\n"
                                f" • {ctx.prefix}ticket add <user> - Add user to ticket\n"
                                f" • {ctx.prefix}ticket remove <user> - Remove user from ticket\n"
                                f" • {ctx.prefix}ticket claim - Claim a ticket (support only)\n"
                                f"⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯"
                                )
            embed.timestamp = datetime.utcnow()
            embed.set_footer(
                text=f"Request by {ctx.author.name} | {datetime.now().strftime('%I:%M %p')}",
                icon_url=ctx.bot.user.avatar.url
            )
            await ctx.send(embed=embed)

    @ticket.command(name="create", aliases=["new", "open"])
    async def ticket_create(self, ctx):
        """Create a new support ticket"""
        # Check if user already has an open ticket
        existing = await TicketManager.get_user_ticket(ctx.guild.id, ctx.author.id)
        if existing:
            channel = ctx.guild.get_channel(existing['channel_id'])
            if channel:
                embed = discord.Embed(
                    description=f"<a:ruby66:1431646044869099600> | You already have an open ticket!{channel.mention}",
                    color=discord.Color.red()
                )
                await ctx.send(embed=embed)
                return
        # Auto-create category if not exists
        category = discord.utils.get(ctx.guild.categories, name="Tickets")
        if not category:
            category = await ctx.guild.create_category(
                name="Tickets",
                position=0
            )
        
        # Generate ticket number
        ticket_count = await TicketManager.get_ticket_count(ctx.guild.id)
        ticket_num = ticket_count + 1
        
        # Create channel with proper permissions
        overwrites = {
            ctx.guild.default_role: discord.PermissionOverwrite(view_channel=False),
            ctx.author: discord.PermissionOverwrite(
                view_channel=True,
                send_messages=True,
                attach_files=True,
                embed_links=True,
                read_message_history=True
            ),
            ctx.guild.me: discord.PermissionOverwrite(
                view_channel=True,
                send_messages=True,
                manage_channels=True,
                manage_messages=True
            )
        }
        
        channel = await category.create_text_channel(
            name=f"{ctx.author.name.lower().replace(' ', '-')}-ticket-{ticket_num:04d}",
            overwrites=overwrites,
            topic=f"Ticket created by {ctx.author} ({ctx.author.id})"
        )
        
        # Save to database
        await TicketManager.create_ticket(
            guild_id=ctx.guild.id,
            user_id=ctx.author.id,
            channel_id=channel.id,
            ticket_number=ticket_num
        )
        
        # Send ticket embed
        embed = discord.Embed(
          title="**Ticket Opened**",
          description="Our staff will assist you shortly!",
          color=discord.Color.light_grey(),
          timestamp=datetime.utcnow()
        )
        embed.set_footer(
        text=f"Created by {ctx.author}",
        icon_url=ctx.client.user.display_avatar.url if hasattr(ctx, 'client') else ctx.bot.user.display_avatar.url
        )
        
        control_view = TicketControlView()
        await channel.send(content=ctx.author.mention, embed=embed, view=control_view)
        
        embed = discord.Embed(
            description=f"<a:Verify:1430158875608481833> | Your ticket has been successfully created:{channel.mention}",
            color=discord.Color.green(),
            timestamp=datetime.utcnow()
        )
        embed.set_footer(text="Thank you for contacting support!")

        await ctx.send(embed=embed, delete_after=10)
    
    @ticket.command(name="close", aliases=["end", "delete"])
    async def ticket_close(self, ctx):
        """Close the current ticket"""
        ticket = await TicketManager.get_ticket_by_channel(ctx.channel.id)
        if not ticket:
            await ctx.send(
                f"{Emotes.ERROR} This is not a valid ticket channel!",
                delete_after=5
            )
            return
        
        # Check permissions
        is_support = False
        if hasattr(Config, 'SUPPORT_ROLE_IDS') and Config.SUPPORT_ROLE_IDS:
            is_support = any(role.id in Config.SUPPORT_ROLE_IDS for role in ctx.author.roles)
        
        if ctx.author.id != ticket['user_id'] and not is_support and not ctx.author.guild_permissions.administrator:
            await ctx.send(
                f"{Emotes.ERROR} Only the ticket creator or support staff can close this ticket!",
                delete_after=5
            )
            return
        
        embed = discord.Embed(
            description=f"<a:ruby66:1431646044869099600> | Closing ticket in 2 seconds...",
            color=discord.Color.red()
        )
        await ctx.send(embed=embed, delete_after=10)
        await asyncio.sleep(2)
        
        # Update database
        await TicketManager.close_ticket(ctx.channel.id, ctx.author.id)
        
        # Rename channel
        channel = ctx.channel
        old_name = channel.name
        new_name = old_name.replace("-ticket-", "-closed-")
        await channel.edit(name=f"closed-{new_name}")
        
        # Send to log channel if configured
        if hasattr(Config, 'TICKET_LOG_CHANNEL_ID') and Config.TICKET_LOG_CHANNEL_ID:
            log_channel = ctx.guild.get_channel(Config.TICKET_LOG_CHANNEL_ID)
            if log_channel:
                embed = discord.Embed(
                    title=f"{Emotes.TICKET} Ticket Closed",
                    description=f"**Ticket:** #{ticket['ticket_number']:04d}\n"
                               f"**Creator:** <@{ticket['user_id']}>\n"
                               f"**Closed by:** {ctx.author.mention}",
                    color=discord.Color.red(),
                    timestamp=datetime.utcnow()
                )
                await log_channel.send(embed=embed)
        
        # Send closed embed with buttons
        close_embed = discord.Embed(
            title="Ticket Closed",
            description=f"Closed by {ctx.author.mention}",
            color=discord.Color.red(),
            timestamp=datetime.utcnow()
        )
        close_embed.set_footer(text=f"Time: {datetime.now().strftime('%I:%M %p')}")
        
        close_view = ClosedTicketView()
        await ctx.channel.send(embed=close_embed, view=close_view)
    
    @ticket.command(name="setup", aliases=["ts"])
    @commands.has_permissions(manage_channels=True)
    async def ticket_setup(self, ctx, channel: Optional[discord.TextChannel] = None):
        """Setup the ticket panel in a specific channel"""
        target_channel = channel or ctx.channel

        embed = discord.Embed(
            title="Ticket Panel",
            description=(
                "**Create a Ticket**\n"
                "  • Click the button below to open a ticket.\n"
                f"  • {ctx.guild.name} Support System\n"
                f"⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯"
            ),
            color=discord.Colour.light_gray(),
            timestamp= datetime.utcnow()
        )

        embed.set_footer(
            text=f"{ctx.guild.name} • {datetime.now().strftime('%I:%M %p')}",
            icon_url=ctx.bot.user.avatar.url
        )
        view = TicketView()
        await target_channel.send(embed=embed, view=view)
    
    @ticket.command(name="add", aliases=["adduser"])
    async def ticket_add(self, ctx, user: discord.Member):
        """Add a user to the current ticket"""
        ticket = await TicketManager.get_ticket_by_channel(ctx.channel.id)
        if not ticket:
            await ctx.send(
                f"{Emotes.ERROR} This is not a valid ticket channel!",
                delete_after=5
            )
            return
        
        # Check if user has permission
        is_support = False
        if hasattr(Config, 'SUPPORT_ROLE_IDS') and Config.SUPPORT_ROLE_IDS:
            is_support = any(role.id in Config.SUPPORT_ROLE_IDS for role in ctx.author.roles)
        
        if ctx.author.id != ticket['user_id'] and not is_support and not ctx.author.guild_permissions.administrator:
            await ctx.send(
                f"{Emotes.ERROR} You don't have permission to add users to this ticket!",
                delete_after=5
            )
            return
        
        await ctx.channel.set_permissions(
            user,
            view_channel=True,
            send_messages=True,
            read_message_history=True,
            attach_files=True,
            embed_links=True
        )
        
        embed = discord.Embed(
            description=f"<a:ruby66:1431646044869099600> | {user.mention} has been added to the ticket!",
            color=discord.Color.red()
        )
        await ctx.send(embed=embed, delete_after=5)
    
    @ticket.command(name="remove", aliases=["removeuser"])
    async def ticket_remove(self, ctx, user: discord.Member):
        """Remove a user from the current ticket"""
        ticket = await TicketManager.get_ticket_by_channel(ctx.channel.id)
        if not ticket:
            await ctx.send(
                f"<:Natsukino:1438720817776169060> | This is not a valid ticket channel!",
                delete_after=5
            )
            return
        
        if user.id == ticket['user_id']:
            embed = discord.Embed(
                description=f"<:Natsukino:1438720817776169060> | You cannot remove the ticket creator!",
                color=discord.Color.red()
            )
            await ctx.send(embed=embed, delete_after=5)
            return
        
        # Check if user has permission
        is_support = False
        if hasattr(Config, 'SUPPORT_ROLE_IDS') and Config.SUPPORT_ROLE_IDS:
            is_support = any(role.id in Config.SUPPORT_ROLE_IDS for role in ctx.author.roles)
        
        if ctx.author.id != ticket['user_id'] and not is_support and not ctx.author.guild_permissions.administrator:
            embed = discord.Embed(
                description=f"<:Natsukino:1438720817776169060> | You don't have permission to remove users from this ticket!",
                color=discord.Color.red()
            )
            await ctx.send(embed=embed, delete_after=5)
            return
        
        await ctx.channel.set_permissions(user, overwrite=None)
        
        embed =discord.Embed(
            description=f"<:Natsukicheck:1438718749409673246> | {user.mention} have been removed from the ticket!",
            color=discord.Color.pink()
       )
        await ctx.send(embed=embed, delete_after=5)
    
    @ticket.command(name="claim")
    async def ticket_claim(self, ctx):
        """Claim a ticket (support staff only)"""
        is_support = False
        if hasattr(Config, 'SUPPORT_ROLE_IDS') and Config.SUPPORT_ROLE_IDS:
            is_support = any(role.id in Config.SUPPORT_ROLE_IDS for role in ctx.author.roles)
        
        if not is_support and not ctx.author.guild_permissions.administrator:
            embed=discord.Embed(
                description=f"<:Natsukino:1438720817776169060> Only support staff can claim tickets!",
                color=discord.Color.pink()
            )
            await ctx.send(embed=embed, delete_after=5)
            return
        
        ticket = await TicketManager.get_ticket_by_channel(ctx.channel.id)
        if not ticket:
            embed=discord.Embed(
                description=f"<:Natsukino:1438720817776169060> | This is not a valid ticket channel!",
                color=discord.Color.pink()
            )
            await ctx.send(embed=embed, delete_after=5)
            return
        
        if ticket.get('claimed_by'):
            embed =discord.Embed(
                description=f"<:Natsukino:1438720817776169060> | This ticket is already claimed by <@{ticket['claimed_by']}>!",
                color=discord.Color.pink()
            )
            await ctx.send(embed=embed, delete_after=5)
            
            return
        
        await TicketManager.claim_ticket(ctx.channel.id, ctx.author.id)
        
        embed = discord.Embed(
            description=f"<:Natsukicheck:1438718749409673246> {ctx.author.mention} has claimed this ticket!",
            color=discord.Color.blurple(),
            timestamp=datetime.utcnow()
        )
        await ctx.send(embed=embed)


async def setup(bot: commands.Bot):
    await bot.add_cog(Ticket(bot))