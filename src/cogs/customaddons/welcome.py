import discord
from discord.ext import commands
from datetime import datetime
from typing import Optional
import asyncio

from utils.models.customutils import WelcomeManager
from utils.config import Config
from utils.emotes import Emotes
class WelcomeSetupDropdown(discord.ui.Select):
    def __init__(self, current_settings: dict):
        options = [
            discord.SelectOption(
                label="Edit Message (Title, Description, Footer)",
                description="Edit your embed title, description, and footer.",
                emoji="📝",
                value="message"
            ),
            discord.SelectOption(
                label="Edit Thumbnail Image",
                description="Small image on the right side of embed",
                emoji="🖼️",
                value="thumbnail"
            ),
            discord.SelectOption(
                label="Edit Main Image",
                description="Edit your embed image",
                emoji="🖼️",
                value="image"
            ),
            discord.SelectOption(
                label="Edit Footer Icon",
                description="Small icon near footer message",
                emoji="🖼️",
                value="footer_icon"
            ),
            discord.SelectOption(
                label="Edit Embed Color",
                description="Change the color of the embed",
                emoji="🎨",
                value="color"
            )
        ]
        super().__init__(placeholder="Select an option to design the message.", options=options)
        self.current_settings = current_settings

    async def callback(self, interaction: discord.Interaction):
        choice = self.values[0]
        
        if choice == "message":
            modal = CombinedEditModal(self.current_settings)
            await interaction.response.send_modal(modal)
        elif choice in ["thumbnail", "image", "footer_icon"]:
            modal = ImageEditModal(choice, self.current_settings.get(choice, ""))
            await interaction.response.send_modal(modal)
        elif choice == "color":
            modal = ColorEditModal(self.current_settings.get('color', "#00ff00"))
            await interaction.response.send_modal(modal)

class CombinedEditModal(discord.ui.Modal, title="Edit Embed Message"):
    def __init__(self, current_settings: dict):
        super().__init__()
        
        self.title_input = discord.ui.TextInput(
            label="Embed Title",
            default=current_settings.get("title", ""),
            style=discord.TextStyle.short,
            required=False
        )
        self.description_input = discord.ui.TextInput(
            label="Embed Description",
            default=current_settings.get("description", ""),
            style=discord.TextStyle.paragraph,
            required=False
        )
        self.footer_input = discord.ui.TextInput(
            label="Embed Footer",
            default=current_settings.get("footer", ""),
            style=discord.TextStyle.short,
            required=False
        )
        
        self.add_item(self.title_input)
        self.add_item(self.description_input)
        self.add_item(self.footer_input)

    async def on_submit(self, interaction: discord.Interaction):
        title = self.title_input.value.strip()
        description = self.description_input.value.strip()
        footer = self.footer_input.value.strip()
        
        await WelcomeManager.update_settings(
            guild_id=interaction.guild.id,
            title=title,
            description=description,
            footer=footer
        )
        
        embed = discord.Embed(
            title="✅ Embed Updated!",
            description=f"**Title:** {title or 'Not set'}\n"
                        f"**Description:** {description or 'Not set'}\n"
                        f"**Footer:** {footer or 'Not set'}",
            color=discord.Color.green()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)


class WelcomeSetupView(discord.ui.View):
    def __init__(self, current_settings: dict):
        super().__init__(timeout=180)
        self.add_item(WelcomeSetupDropdown(current_settings))

class TextEditModal(discord.ui.Modal, title="Edit Welcome Embed"):
    def __init__(self, field: str, current_value: str):
        super().__init__()
        self.field = field
        self.current_value = current_value
        
        self.text_input = discord.ui.TextInput(
            label=f"Enter new {field}",
            placeholder=f"Current: {current_value[:50] if current_value else 'Not set'}",
            default=current_value,
            style=discord.TextStyle.paragraph if field == "description" else discord.TextStyle.short,
            max_length=4000 if field == "description" else 256,
            required=False
        )
        self.add_item(self.text_input)

    async def on_submit(self, interaction: discord.Interaction):
        new_value = self.text_input.value.strip()
        
        # Update settings in database
        await WelcomeManager.update_settings(
            guild_id=interaction.guild.id,
            **{self.field: new_value}
        )
        
        embed = discord.Embed(
            title=f"{Emotes.SUCCESS} {self.field.title()} Updated!",
            description=f"**New {self.field}:**\n{new_value if new_value else 'Not set'}",
            color=discord.Color.green()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)

class ImageEditModal(discord.ui.Modal, title="Edit Image URL"):
    def __init__(self, field: str, current_value: str):
        super().__init__()
        self.field = field
        self.current_value = current_value
        
        self.url_input = discord.ui.TextInput(
            label=f"Enter {field} URL",
            placeholder="https://example.com/image.png",
            default=current_value,
            style=discord.TextStyle.short,
            required=False
        )
        self.add_item(self.url_input)

    async def on_submit(self, interaction: discord.Interaction):
        new_url = self.url_input.value.strip()
        
        # Update settings in database
        await WelcomeManager.update_settings(
            guild_id=interaction.guild.id,
            **{self.field: new_url}
        )
        
        embed = discord.Embed(
            title=f"{Emotes.SUCCESS} {self.field.replace('_', ' ').title()} Updated!",
            description=f"**New URL:**\n{new_url if new_url else 'Not set'}",
            color=discord.Color.green()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)

class ColorEditModal(discord.ui.Modal, title="Edit Embed Color"):
    def __init__(self, current_value: str):
        super().__init__()
        self.current_value = current_value
        
        self.color_input = discord.ui.TextInput(
            label="Enter color (hex or name)",
            placeholder="#00ff00 or green",
            default=current_value,
            style=discord.TextStyle.short,
            max_length=7,
            required=False
        )
        self.add_item(self.color_input)

    async def on_submit(self, interaction: discord.Interaction):
        color_value = self.color_input.value.strip()
        
        # Update settings in database
        await WelcomeManager.update_settings(
            guild_id=interaction.guild.id,
            color=color_value
        )
        
        embed = discord.Embed(
            title=f"{Emotes.SUCCESS} Color Updated!",
            description=f"**New Color:** {color_value if color_value else 'Default'}",
            color=discord.Color.green()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)

class Welcome(commands.Cog):
    """Advanced welcome system with customization"""
    
    def __init__(self, bot: commands.Bot):
        self.bot = bot
    
    async def cog_load(self):
        """Called when the cog is loaded"""
        await WelcomeManager.init_db()
        print(f"{Emotes.SUCCESS} Welcome system loaded!")
    
    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        """Triggered when a member joins the server"""
        if member.bot:
            return
        
        settings = await WelcomeManager.get_settings(member.guild.id)
        if not settings or not settings.get('enabled'):
            return
        
        welcome_channel_id = settings.get('channel_id', Config.WELCOME_CHANNEL_ID)
        if not welcome_channel_id:
            return
        
        channel = member.guild.get_channel(welcome_channel_id)
        if not channel:
            return
        
        # Create welcome embed with custom settings
        embed = await self.create_welcome_embed(member, settings)
        
        try:
            welcome_msg = await channel.send(content=member.mention, embed=embed)
            
            # Auto-delete welcome message after X seconds
            if settings.get('auto_delete_after'):
                await asyncio.sleep(settings['auto_delete_after'])
                try:
                    await welcome_msg.delete()
                except:
                    pass
        except discord.Forbidden:
            print(f"{Emotes.ERROR} No permission to send welcome message in {channel.name}")
    
    async def create_welcome_embed(self, member: discord.Member, settings: dict) -> discord.Embed:
        """Create welcome embed with custom settings"""
        # Get custom values or use defaults
        title = settings.get('title', f"{Emotes.WAVE} Welcome to {member.guild.name}!")
        description = settings.get('description', Config.DEFAULT_WELCOME_MESSAGE)
        footer = settings.get('footer', f"Member #{member.guild.member_count}")
        color = self.parse_color(settings.get('color', "green"))
        
        # Replace placeholders in description
        description = description.replace("{user}", member.mention)
        description = description.replace("{username}", str(member))
        description = description.replace("{server}", member.guild.name)
        description = description.replace("{membercount}", str(member.guild.member_count))
        
        embed = discord.Embed(
            title=title,
            description=description,
            color=color,
            timestamp=datetime.utcnow()
        )
        
        # Set thumbnail (user avatar or custom)
        if settings.get('thumbnail'):
            embed.set_thumbnail(url=settings['thumbnail'])
        elif member.avatar:
            embed.set_thumbnail(url=member.display_avatar.url)
        
        # Set main image
        if settings.get('image'):
            embed.set_image(url=settings['image'])
        
        # Set footer
        footer_icon = settings.get('footer_icon')
        if footer_icon:
            embed.set_footer(text=footer, icon_url=footer_icon)
        else:
            embed.set_footer(text=footer)
        
        # Add member info field
        embed.add_field(
            name=f"{Emotes.INFO} Member Info",
            value=f"**Account Created:** <t:{int(member.created_at.timestamp())}:R>\n"
                  f"**Member #{member.guild.member_count}**",
            inline=False
        )
        
        # Auto-role assignment note
        if settings.get('auto_role_id'):
            auto_role = member.guild.get_role(settings['auto_role_id'])
            if auto_role:
                embed.add_field(
                    name=f"{Emotes.SUCCESS} Role Assigned",
                    value=f"You have been given the {auto_role.mention} role!",
                    inline=False
                )
        
        return embed
    
    def parse_color(self, color_str: str) -> discord.Color:
        """Parse color string to discord.Color"""
        try:
            if color_str.startswith('#'):
                return discord.Color(int(color_str[1:], 16))
            else:
                # Try to get color by name
                color_lower = color_str.lower()
                color_map = {
                    'red': discord.Color.red(),
                    'green': discord.Color.green(),
                    'blue': discord.Color.blue(),
                    'gold': discord.Color.gold(),
                    'purple': discord.Color.purple(),
                    'orange': discord.Color.orange(),
                    'teal': discord.Color.teal(),
                    'magenta': discord.Color.magenta(),
                    'dark_red': discord.Color.dark_red(),
                    'dark_green': discord.Color.dark_green(),
                    'dark_blue': discord.Color.dark_blue(),
                    'dark_purple': discord.Color.dark_purple(),
                    'dark_teal': discord.Color.dark_teal(),
                    'dark_magenta': discord.Color.dark_magenta(),
                    'dark_gold': discord.Color.dark_gold(),
                    'dark_orange': discord.Color.dark_orange(),
                }
                return color_map.get(color_lower, discord.Color.green())
        except:
            return discord.Color.green()
    
    @commands.Cog.listener()
    async def on_member_remove(self, member: discord.Member):
        """Triggered when a member leaves the server"""
        if member.bot:
            return
        
        settings = await WelcomeManager.get_settings(member.guild.id)
        if not settings or not settings.get('goodbye_enabled'):
            return
        
        goodbye_channel_id = settings.get('goodbye_channel_id')
        if not goodbye_channel_id:
            return
        
        channel = member.guild.get_channel(goodbye_channel_id)
        if not channel:
            return
        
        # Get custom goodbye message or use default
        message = settings.get('goodbye_message', Config.DEFAULT_GOODBYE_MESSAGE)
        
        # Replace placeholders
        message = message.replace("{user}", str(member))
        message = message.replace("{username}", str(member))
        message = message.replace("{server}", member.guild.name)
        message = message.replace("{membercount}", str(member.guild.member_count))
        
        embed = discord.Embed(
            description=message,
            color=discord.Color.red(),
            timestamp=datetime.utcnow()
        )
        
        if member.avatar:
            embed.set_thumbnail(url=member.display_avatar.url)
        
        embed.set_footer(text=f"Member count: {member.guild.member_count}")
        
        try:
            await channel.send(embed=embed)
        except discord.Forbidden:
            pass

    # PREFIX COMMANDS START HERE
    
    @commands.group(name="welcome", invoke_without_command=True)
    @commands.has_permissions(administrator=True)
    async def welcome_group(self, ctx):
        """Welcome system configuration commands"""
        embed = discord.Embed(
            title=f"{Emotes.WAVE} Welcome System",
            description="Available commands:\n\n"
                       "**Setup & Management:**\n"
                       "• `welcome setup` - Interactive setup\n"
                       "• `welcome preview` - Preview welcome message\n"
                       "• `welcome disable` - Disable welcome system\n"
                       "• `welcome settings` - View current settings\n\n"
                       "**Embed Customization:**\n"
                       "• `welcome edit <component> <value>` - Edit specific component\n"
                       "• `welcome remove <component>` - Remove custom component\n\n"
                       "**Components:** title, description, footer, thumbnail, image, footer_icon, color",
            color=discord.Color.blue()
        )
        await ctx.send(embed=embed)
    
    @welcome_group.command(name="setup")
    @commands.has_permissions(administrator=True)
    async def welcome_setup(self, ctx, channel: discord.TextChannel = None, auto_role: discord.Role = None):
        """Setup welcome system with interactive dropdown editor
        
        Example:
        `welcome setup #welcome-channel @NewMember`
        `welcome setup #welcome-channel`
        """
        if channel is None:
            embed = discord.Embed(
                title=f"{Emotes.ERROR} Missing Channel",
                description="Please specify a channel for welcome messages!\n"
                           "**Usage:** `welcome setup #channel`",
                color=discord.Color.red()
            )
            await ctx.send(embed=embed)
            return
        
        # Get current settings or create default
        current_settings = await WelcomeManager.get_settings(ctx.guild.id) or {}
        
        # Update basic settings
        await WelcomeManager.update_settings(
            guild_id=ctx.guild.id,
            enabled=True,
            channel_id=channel.id,
            auto_role_id=auto_role.id if auto_role else None,
            show_buttons=True
        )
        
        embed = discord.Embed(
            title=f"{Emotes.SUCCESS} Welcome System Setup Started!",
            description=f"**Basic Configuration:**\n"
                       f"• Channel: {channel.mention}\n"
                       f"• Auto-role: {auto_role.mention if auto_role else 'None'}\n"
                       f"• Buttons: Enabled\n\n"
                       f"**Use the dropdown below to customize your welcome embed:**",
            color=discord.Color.green()
        )
        
        view = WelcomeSetupView(current_settings)
        await ctx.send(embed=embed, view=view)
    
    @welcome_group.command(name="edit")
    @commands.has_permissions(administrator=True)
    async def welcome_edit(self, ctx, component: str = None, *, value: str = None):
        """Edit specific welcome embed component
        
        Components: title, description, footer, thumbnail, image, footer_icon, color
        
        Examples:
        `welcome edit title "🎉 Welcome to our server!"`
        `welcome edit description "Hello {user}, welcome to {server}!"`
        `welcome edit color "#ff0000"`
        `welcome edit thumbnail https://example.com/image.png`
        """
        valid_components = ["title", "description", "footer", "thumbnail", "image", "footer_icon", "color"]
        
        if component is None or value is None:
            embed = discord.Embed(
                title=f"{Emotes.ERROR} Missing Parameters",
                description="Please specify both component and value!\n\n"
                           f"**Valid Components:** {', '.join(valid_components)}\n\n"
                           "**Usage:** `welcome edit <component> <value>`\n"
                           "**Example:** `welcome edit title \"Welcome to our server!\"`",
                color=discord.Color.red()
            )
            await ctx.send(embed=embed)
            return
        
        if component.lower() not in valid_components:
            embed = discord.Embed(
                title=f"{Emotes.ERROR} Invalid Component",
                description=f"**Valid components are:** {', '.join(valid_components)}\n\n"
                           "**Examples:**\n"
                           "• `welcome edit title \"Your Title\"`\n"
                           "• `welcome edit description \"Your description\"`\n"
                           "• `welcome edit color green`",
                color=discord.Color.red()
            )
            await ctx.send(embed=embed)
            return
        
        component = component.lower()
        
        # Update the specific component
        update_data = {component: value}
        await WelcomeManager.update_settings(
            guild_id=ctx.guild.id,
            **update_data
        )
        
        embed = discord.Embed(
            title=f"{Emotes.SUCCESS} Welcome Embed Updated!",
            description=f"**{component.replace('_', ' ').title()}** has been updated.",
            color=discord.Color.green()
        )
        
        if component in ["title", "description", "footer"]:
            embed.add_field(name="New Value", value=value[:1024], inline=False)
        elif component == "color":
            embed.add_field(name="New Color", value=value, inline=False)
            try:
                embed.color = self.parse_color(value)
            except:
                pass
        elif component in ["thumbnail", "image", "footer_icon"]:
            embed.add_field(name="New URL", value=value, inline=False)
        
        await ctx.send(embed=embed)
    
    @welcome_group.command(name="remove")
    @commands.has_permissions(administrator=True)
    async def welcome_remove(self, ctx, component: str = None):
        """Remove specific welcome embed component (reset to default)
        
        Components: title, description, footer, thumbnail, image, footer_icon, color
        
        Examples:
        `welcome remove title`
        `welcome remove thumbnail`
        `welcome remove color`
        """
        valid_components = ["title", "description", "footer", "thumbnail", "image", "footer_icon", "color"]
        
        if component is None:
            embed = discord.Embed(
                title=f"{Emotes.ERROR} Missing Component",
                description=f"Please specify which component to remove!\n\n"
                           f"**Valid Components:** {', '.join(valid_components)}\n\n"
                           "**Usage:** `welcome remove <component>`\n"
                           "**Example:** `welcome remove title`",
                color=discord.Color.red()
            )
            await ctx.send(embed=embed)
            return
        
        if component.lower() not in valid_components:
            embed = discord.Embed(
                title=f"{Emotes.ERROR} Invalid Component",
                description=f"**Valid components are:** {', '.join(valid_components)}",
                color=discord.Color.red()
            )
            await ctx.send(embed=embed)
            return
        
        component = component.lower()
        
        # Remove the specific component by setting it to None
        update_data = {component: None}
        await WelcomeManager.update_settings(
            guild_id=ctx.guild.id,
            **update_data
        )
        
        embed = discord.Embed(
            title=f"{Emotes.SUCCESS} Component Removed!",
            description=f"**{component.replace('_', ' ').title()}** has been reset to default.",
            color=discord.Color.green()
        )
        
        await ctx.send(embed=embed)
    
    @welcome_group.command(name="preview")
    @commands.has_permissions(administrator=True)
    async def welcome_preview(self, ctx):
        """Preview the current welcome message"""
        settings = await WelcomeManager.get_settings(ctx.guild.id)
        if not settings or not settings.get('enabled'):
            embed = discord.Embed(
                title=f"{Emotes.ERROR} Welcome System Not Configured",
                description="Use `welcome setup` to configure the welcome system first.",
                color=discord.Color.red()
            )
            await ctx.send(embed=embed)
            return
        
        # Create preview embed
        embed = await self.create_welcome_embed(ctx.author, settings)
        embed.title = f"🔍 PREVIEW: {embed.title}"
        
        
        await ctx.send(
            content="**Preview of Welcome Message:**",
            embed=embed,
        )
    
    @welcome_group.command(name="disable")
    @commands.has_permissions(administrator=True)
    async def welcome_disable(self, ctx):
        """Disable welcome system"""
        await WelcomeManager.update_settings(
            guild_id=ctx.guild.id,
            enabled=False
        )
        
        embed = discord.Embed(
            title=f"{Emotes.SUCCESS} Welcome System Disabled",
            description="Welcome messages will no longer be sent when members join.",
            color=discord.Color.green()
        )
        
        await ctx.send(embed=embed)
    
    @welcome_group.command(name="settings")
    @commands.has_permissions(administrator=True)
    async def welcome_settings(self, ctx):
        """View current welcome system settings"""
        settings = await WelcomeManager.get_settings(ctx.guild.id) or {}
        
        embed = discord.Embed(
            title=f"{Emotes.GEAR} Welcome System Settings",
            color=discord.Color.blue()
        )
        
        # Basic settings
        embed.add_field(
            name="Status",
            value="✅ Enabled" if settings.get('enabled') else "❌ Disabled",
            inline=True
        )
        
        channel = ctx.guild.get_channel(settings.get('channel_id', 0))
        embed.add_field(
            name="Channel",
            value=channel.mention if channel else "Not set",
            inline=True
        )
        
        # Embed settings
        embed.add_field(
            name="Custom Title",
            value="✅ Set" if settings.get('title') else "❌ Default",
            inline=True
        )
        
        embed.add_field(
            name="Custom Description",
            value="✅ Set" if settings.get('description') else "❌ Default",
            inline=True
        )
        
        embed.add_field(
            name="Custom Footer",
            value="✅ Set" if settings.get('footer') else "❌ Default",
            inline=True
        )
        
        embed.add_field(
            name="Custom Color",
            value="✅ Set" if settings.get('color') else "❌ Default",
            inline=True
        )
        
        embed.add_field(
            name="Buttons",
            value="✅ Enabled" if settings.get('show_buttons', True) else "❌ Disabled",
            inline=True
        )
        
        await ctx.send(embed=embed)
    
    @commands.command(name="goodbye_setup")
    @commands.has_permissions(administrator=True)
    async def goodbye_setup(self, ctx, channel: discord.TextChannel = None, *, message: str = None):
        """Configure goodbye system
        
        Examples:
        `goodbye_setup #goodbye-channel`
        `goodbye_setup #goodbye-channel Goodbye {user}, we'll miss you!`
        """
        if channel is None:
            embed = discord.Embed(
                title=f"{Emotes.ERROR} Missing Channel",
                description="Please specify a channel for goodbye messages!\n\n"
                           "**Usage:** `goodbye_setup #channel [message]`\n"
                           "**Example:** `goodbye_setup #goodbye-channel Goodbye {user}!`",
                color=discord.Color.red()
            )
            await ctx.send(embed=embed)
            return
        
        await WelcomeManager.update_settings(
            guild_id=ctx.guild.id,
            goodbye_enabled=True,
            goodbye_channel_id=channel.id,
            goodbye_message=message or Config.DEFAULT_GOODBYE_MESSAGE
        )
        
        embed = discord.Embed(
            title=f"{Emotes.SUCCESS} Goodbye System Configured!",
            description=f"Goodbye messages will be sent to {channel.mention}",
            color=discord.Color.green()
        )
        
        if message:
            embed.add_field(name="Custom Message", value=message[:1024], inline=False)
        
        await ctx.send(embed=embed)
    
    @commands.command(name="welcome_test")
    @commands.has_permissions(administrator=True)
    async def welcome_test(self, ctx):
        """Test the welcome message with your account"""
        settings = await WelcomeManager.get_settings(ctx.guild.id)
        if not settings or not settings.get('enabled'):
            embed = discord.Embed(
                title=f"{Emotes.ERROR} Welcome System Not Configured",
                description="Use `welcome setup` to configure the welcome system first.",
                color=discord.Color.red()
            )
            await ctx.send(embed=embed)
            return
        
        # Trigger welcome event manually
        await self.on_member_join(ctx.author)
        embed = discord.Embed(
            title=f"{Emotes.SUCCESS} Welcome Test Sent!",
            description="Check the welcome channel to see the test message.",
            color=discord.Color.green()
        )
        await ctx.send(embed=embed)


async def setup(bot: commands.Bot):
    await bot.add_cog(Welcome(bot))