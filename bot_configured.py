import discord
from discord.ext import commands, tasks
from discord import app_commands
import json
import asyncio
from datetime import datetime, timedelta
import os
from dotenv import load_dotenv
import requests
import re
from bs4 import BeautifulSoup
import sys

# Load environment variables
# Explicitly load .env file from the script's directory
script_dir = os.path.dirname(os.path.abspath(__file__))
dotenv_path = os.path.join(script_dir, '.env')

print("--- Environment Debugging ---")
print(f"Script directory: {script_dir}")
print(f"Looking for .env file at: {dotenv_path}")

if os.path.exists(dotenv_path):
    print(".env file found. Attempting to read and load.")
    try:
        with open(dotenv_path, 'r', encoding='utf-8-sig') as f:
            print("Contents of .env file:")
            print(f.read())
        
        # Explicitly load the .env file, handling the BOM with 'utf-8-sig'
        load_dotenv(dotenv_path=dotenv_path, override=True, encoding='utf-8-sig')
        
        # Check the environment variable immediately
        token_check = os.getenv("DISCORD_TOKEN")
        print(f"Value of DISCORD_TOKEN after load_dotenv: '{token_check}'")
        
    except Exception as e:
        print(f"Error reading or processing .env file: {e}", file=sys.stderr)
else:
    print(".env file not found.", file=sys.stderr)

print("--------------------------")

# Bot configuration - Using only necessary intents
intents = discord.Intents.default()
intents.message_content = True
# Remove privileged intents that aren't needed
intents.presences = False
intents.members = False

class MyBot(commands.Bot):
    async def setup_hook(self):
        await self.add_cog(TimerBot(self))
        try:
            synced = await self.tree.sync()
            print(f"Synced {len(synced)} command(s)")
        except Exception as e:
            print(f"Failed to sync commands: {e}")

bot = MyBot(command_prefix='!', intents=intents)

# Configuration
UPDATE_INTERVAL_HOURS = 12
BOT_TOKEN = os.getenv("DISCORD_TOKEN")

# Channel configuration file
CHANNEL_CONFIG_FILE = 'channel_config.json'

def load_channel_config():
    """Load channel configuration for each server"""
    try:
        with open(CHANNEL_CONFIG_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        # Default configuration
        default_config = {
            "738172646474252354": {  # Your original channel ID as default
                "channel_id": 738172646474252354,
                "last_message_id": None
            }
        }
        save_channel_config(default_config)
        return default_config

def save_channel_config(config):
    """Save channel configuration"""
    with open(CHANNEL_CONFIG_FILE, 'w', encoding='utf-8') as f:
        json.dump(config, f, indent=2, ensure_ascii=False)

def get_channel_id(guild_id):
    """Get channel ID for a specific server"""
    config = load_channel_config()
    guild_id_str = str(guild_id)
    if guild_id_str in config:
        return config[guild_id_str]["channel_id"]
    return None

def set_channel_id(guild_id, channel_id):
    """Set channel ID for a specific server"""
    config = load_channel_config()
    guild_id_str = str(guild_id)
    if guild_id_str not in config:
        config[guild_id_str] = {}
    config[guild_id_str]["channel_id"] = channel_id
    config[guild_id_str]["last_message_id"] = None
    save_channel_config(config)

def get_last_message_id(guild_id):
    """Get the last message ID for a server"""
    config = load_channel_config()
    guild_id_str = str(guild_id)
    if guild_id_str in config:
        return config[guild_id_str].get("last_message_id")
    return None

def set_last_message_id(guild_id, message_id):
    """Set the last message ID for a server"""
    config = load_channel_config()
    guild_id_str = str(guild_id)
    if guild_id_str not in config:
        config[guild_id_str] = {}
    config[guild_id_str]["last_message_id"] = message_id
    save_channel_config(config)

def extract_timestamps_from_source():
    """
    Download the source code and extract timestamp data from JavaScript
    """
    url = "https://lcbcountdown.carrd.co/"
    
    try:
        print("Downloading source code...")
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }
        response = requests.get(url, headers=headers)
        response.raise_for_status()
        
        # Get the HTML source
        html_source = response.text
        
        # Save the raw source for inspection
        with open('raw_source.html', 'w', encoding='utf-8') as f:
            f.write(html_source)
        print("Raw source saved to raw_source.html")
        
        # Extract timer configurations from JavaScript
        timer_configs = extract_timer_configs(html_source)
        
        # Parse HTML to get timer divs and their associated event names
        timer_data = parse_timer_divs(html_source)
        
        # Associate timestamps with timer divs
        final_data = associate_timestamps_with_divs(timer_configs, timer_data)
        
        # Save results
        with open('timestamp_data.json', 'w', encoding='utf-8') as f:
            json.dump({
                'scrape_time': datetime.now().isoformat(),
                'url': url,
                'timer_configs': timer_configs,
                'timer_data': final_data
            }, f, indent=2, ensure_ascii=False)
        
        print(f"Results saved to timestamp_data.json")
        return final_data
        
    except Exception as e:
        print(f"Error: {e}")
        return None

def extract_timer_configs(html_source):
    """
    Extract timer configurations from JavaScript in the source code
    """
    timer_configs = {}
    
    # Look for timer configurations in JavaScript
    # Pattern: new timer('timerID', { ... });
    timer_pattern = r"new\s+timer\s*\(\s*['\"]([^'\"]+)['\"],\s*\{([^}]+)\}\s*\)"
    
    matches = re.findall(timer_pattern, html_source, re.DOTALL)
    
    for timer_id, config_str in matches:
        config = {}
        
        # Extract timestamp
        timestamp_match = re.search(r'timestamp:\s*(\d+)', config_str)
        if timestamp_match:
            config['timestamp'] = int(timestamp_match.group(1))
            config['end_time'] = datetime.fromtimestamp(int(timestamp_match.group(1))).isoformat()
        
        # Extract other properties
        mode_match = re.search(r'mode:\s*[\'"]([^\'"]+)[\'"]', config_str)
        if mode_match:
            config['mode'] = mode_match.group(1)
        
        length_match = re.search(r'length:\s*(\d+)', config_str)
        if length_match:
            config['length'] = int(length_match.group(1))
        
        unit_match = re.search(r'unit:\s*[\'"]([^\'"]+)[\'"]', config_str)
        if unit_match:
            config['unit'] = unit_match.group(1)
        
        label_style_match = re.search(r'labelStyle:\s*[\'"]([^\'"]+)[\'"]', config_str)
        if label_style_match:
            config['labelStyle'] = label_style_match.group(1)
        
        timer_configs[timer_id] = config
    
    print(f"Found {len(timer_configs)} timer configurations")
    return timer_configs

def parse_timer_divs(html_source):
    """
    Parse HTML to find timer divs and their associated event names
    """
    soup = BeautifulSoup(html_source, 'html.parser')
    
    # Find all divs with class "container"
    container_divs = soup.find_all('div', class_='container')
    
    timer_data = []
    
    print(f"Found {len(container_divs)} container divs")
    
    for i, container in enumerate(container_divs):
        container_id = container.get('id', 'No ID')
        container_classes = container.get('class', [])
        
        # Determine container category based on content and structure
        container_category = "Unknown"
        
        # Define the mapping from website category to desired bot category
        category_mapping = {
            "UPCOMING": "EVENTS",
            "EVENTS": "EXTRACTIONS",
            "EXTRACTIONS": "CURRENT",
            "CURRENT": "UPCOMING"
        }
        
        # Look for specific headers or content to categorize
        h2_tags = container.find_all('h2')
        for h2 in h2_tags:
            h2_text = h2.get_text().strip().lower()
            if 'upcoming' in h2_text:
                container_category = "UPCOMING"
                break
            elif 'events' in h2_text:
                container_category = "EVENTS"
                break
            elif 'extractions' in h2_text:
                container_category = "EXTRACTIONS"
                break
            elif 'current' in h2_text:
                container_category = "CURRENT"
                break
        
        # If no h2 found, try to categorize by container ID or content
        if container_category == "Unknown":
            # Look for specific text patterns in the container
            container_text = container.get_text().lower()
            
            # Check for extraction-related content
            if any(keyword in container_text for keyword in ['extraction', 'target extraction']):
                container_category = "EXTRACTIONS"
            # Check for current events (maintenance, patch notes, etc.)
            elif any(keyword in container_text for keyword in ['maintenance', 'patch notes', 'announcements']):
                container_category = "CURRENT"
            # Check for upcoming events (seasons, railways, etc.)
            elif any(keyword in container_text for keyword in ['season', 'railway', 'mirror dungeon']):
                container_category = "UPCOMING"
            # Default to events if no specific pattern found
            else:
                container_category = "EVENTS"

        # Apply the mapping to get the final category
        final_category = category_mapping.get(container_category, container_category)
        
        print(f"Container {i+1} (ID: {container_id}) categorized as: {container_category} -> Mapped to: {final_category}")
        
        # Find timer divs in this container
        timer_divs = container.find_all('div', class_='timer')
        
        for j, timer in enumerate(timer_divs):
            timer_id = timer.get('id', 'No ID')
            
            # Find associated event name - IMPROVED DETECTION
            event_name = "Unknown Event"
            event_id = "No ID"
            
            if timer_id != 'No ID':
                # Method 1: Look for p tags with matching ID pattern (textXX for timerXX)
                timer_num_match = re.search(r'timer(\d+)', timer_id)
                if timer_num_match:
                    timer_num = timer_num_match.group(1)
                    
                    # Look for p tags with textXX ID
                    p_tags = container.find_all('p', id=re.compile(f'text{timer_num}'))
                    if p_tags:
                        event_name = p_tags[0].get_text().strip()
                        event_id = p_tags[0].get('id', 'No ID')
                    else:
                        # Method 2: Look for any p tag near the timer
                        nearby_p_tags = timer.find_previous_siblings('p', limit=3)
                        if not nearby_p_tags:
                            nearby_p_tags = timer.find_next_siblings('p', limit=3)
                        
                        if nearby_p_tags:
                            # Get the closest p tag with text
                            for p_tag in nearby_p_tags:
                                text = p_tag.get_text().strip()
                                if text and len(text) > 2:  # Must have meaningful text
                                    event_name = text
                                    event_id = p_tag.get('id', 'No ID')
                                    break
                        
                        # Method 3: Look for any text elements in the container that might be event names
                        if event_name == "Unknown Event":
                            # Look for h1, h2, h3, h4, h5, h6 tags
                            heading_tags = container.find_all(['h1', 'h2', 'h3', 'h4', 'h5', 'h6'])
                            for heading in heading_tags:
                                text = heading.get_text().strip()
                                if text and len(text) > 2 and not text.isdigit():
                                    event_name = text
                                    event_id = heading.get('id', 'No ID')
                                    break
                        
                        # Method 4: Look for span tags with meaningful text
                        if event_name == "Unknown Event":
                            span_tags = container.find_all('span')
                            for span in span_tags:
                                text = span.get_text().strip()
                                if text and len(text) > 2 and not text.isdigit() and not text.startswith('timer'):
                                    event_name = text
                                    event_id = span.get('id', 'No ID')
                                    break
            
            timer_info = {
                'container_index': i + 1,
                'timer_index': j + 1,
                'timer_id': timer_id,
                'event_name': event_name,
                'event_id': event_id,
                'container_id': container_id,
                'container_classes': container_classes,
                'container_category': final_category
            }
            
            timer_data.append(timer_info)
    
    return timer_data

def associate_timestamps_with_divs(timer_configs, timer_data):
    """
    Associate timestamp data with timer divs by matching their IDs
    """
    final_data = []
    
    for timer in timer_data:
        timer_id = timer['timer_id']
        
        # Get timestamp data if available
        timestamp_data = timer_configs.get(timer_id, {})
        
        # Calculate time remaining
        time_remaining = None
        if 'timestamp' in timestamp_data:
            current_time = datetime.now().timestamp()
            remaining_seconds = timestamp_data['timestamp'] - current_time
            
            if remaining_seconds > 0:
                days = int(remaining_seconds // 86400)
                hours = int((remaining_seconds % 86400) // 3600)
                minutes = int((remaining_seconds % 3600) // 60)
                seconds = int(remaining_seconds % 60)
                
                time_remaining = {
                    'days': days,
                    'hours': hours,
                    'minutes': minutes,
                    'seconds': seconds,
                    'total_seconds': int(remaining_seconds)
                }
            else:
                time_remaining = {
                    'days': 0,
                    'hours': 0,
                    'minutes': 0,
                    'seconds': 0,
                    'total_seconds': 0,
                    'status': 'expired'
                }
        
        # Combine timer data with timestamp data
        combined_data = {
            **timer,
            'timestamp_data': timestamp_data,
            'time_remaining': time_remaining,
            'has_timestamp': 'timestamp' in timestamp_data
        }
        
        final_data.append(combined_data)
    
    return final_data

def filter_recent_expired_timers(timer_data, hours_threshold=24, extraction_hours_threshold=336):
    """
    Filter out expired timers that are older than the specified hours.
    Allows for a different threshold for extraction timers.
    """
    current_time = datetime.now()
    general_threshold_time = current_time - timedelta(hours=hours_threshold)
    extraction_threshold_time = current_time - timedelta(hours=extraction_hours_threshold)
    
    filtered_data = []
    for timer in timer_data:
        if timer['has_timestamp'] and timer['timestamp_data']:
            timestamp = timer['timestamp_data'].get('timestamp')
            if timestamp:
                end_time = datetime.fromtimestamp(timestamp)
                
                # Determine which threshold to use
                is_extraction = timer.get('container_category') == "EXTRACTIONS"
                threshold_time = extraction_threshold_time if is_extraction else general_threshold_time
                
                # Keep if not expired, or if expired but within threshold
                if end_time > current_time or end_time > threshold_time:
                    filtered_data.append(timer)
        else:
            # Keep timers without timestamp data
            filtered_data.append(timer)
    
    return filtered_data

class TimerBot(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.update_timers.start()
    
    async def cog_unload(self):
        self.update_timers.cancel()
    
    @app_commands.command(name="setchannel", description="Set the channel for timer updates in this server")
    @app_commands.default_permissions(administrator=True)
    async def set_channel(self, interaction: discord.Interaction):
        """Set the channel for timer updates"""
        channel = interaction.channel
        guild = interaction.guild

        # Ensure the command is used in a server text channel
        if not guild or not isinstance(channel, discord.TextChannel):
            await interaction.response.send_message("❌ This command can only be used in a server's text channel.", ephemeral=True)
            return

        guild_id = guild.id
        
        set_channel_id(guild_id, channel.id)
        
        embed = discord.Embed(
            title="✅ Channel Set Successfully",
            description=f"Timer updates will now be sent to <#{channel.id}>",
            color=0x00ff00
        )
        embed.add_field(
            name="Server Info",
            value=f"**Server:** {guild.name}\n**Channel:** {channel.name}",
            inline=False
        )
        
        await interaction.response.send_message(embed=embed, ephemeral=True)
    
    @app_commands.command(name="test", description="Test the bot by sending a sample timer message")
    async def test_message(self, interaction: discord.Interaction):
        """Test the bot by sending a sample timer message"""
        await interaction.response.defer()
        
        guild_id = interaction.guild_id
        channel_id = get_channel_id(guild_id)
        
        if not channel_id:
            await interaction.followup.send("❌ No channel configured for this server. Use `/setchannel` to set one.", ephemeral=True)
            return
        
        await self.send_timer_update(guild_id)
        await interaction.followup.send("✅ Test message sent!", ephemeral=True)
    
    @app_commands.command(name="update", description="Manually trigger a timer update")
    @app_commands.default_permissions(administrator=True)
    async def manual_update(self, interaction: discord.Interaction):
        """Manually trigger a timer update"""
        await interaction.response.defer()
        
        guild_id = interaction.guild_id
        channel_id = get_channel_id(guild_id)
        
        if not channel_id:
            await interaction.followup.send("❌ No channel configured for this server. Use `/setchannel` to set one.", ephemeral=True)
            return
        
        await self.send_timer_update(guild_id)
        await interaction.followup.send("✅ Manual update completed!", ephemeral=True)
    
    @app_commands.command(name="refresh", description="Manually refresh timer data from the website")
    @app_commands.default_permissions(administrator=True)
    async def refresh_data(self, interaction: discord.Interaction):
        """Manually refresh timer data from the website"""
        await interaction.response.defer()
        
        guild_id = interaction.guild_id
        channel_id = get_channel_id(guild_id)
        
        if not channel_id:
            await interaction.followup.send("❌ No channel configured for this server. Use `/setchannel` to set one.", ephemeral=True)
            return
        
        await interaction.followup.send("🔄 Refreshing timer data from website...", ephemeral=True)
        
        # Update timer data
        results = extract_timestamps_from_source()
        if results:
            await self.send_timer_update(guild_id)
            await interaction.followup.send("✅ Timer data refreshed and update sent!", ephemeral=True)
        else:
            await interaction.followup.send("❌ Failed to refresh timer data!", ephemeral=True)
    
    @tasks.loop(hours=UPDATE_INTERVAL_HOURS)
    async def update_timers(self):
        """Automatically update timers every 12 hours"""
        # First refresh the data
        print("🔄 Refreshing timer data...")
        extract_timestamps_from_source()
        
        # Then send updates to all configured servers
        config = load_channel_config()
        for guild_id_str in config:
            guild_id = int(guild_id_str)
            await self.send_timer_update(guild_id)
    
    @update_timers.before_loop
    async def before_update_timers(self):
        """Wait until bot is ready before starting the loop"""
        await self.bot.wait_until_ready()
        
        # Initial data fetch
        print("🔄 Performing initial timer data fetch...")
        extract_timestamps_from_source()
    
    async def send_timer_update(self, guild_id):
        """Send timer update to the configured channel for a specific server"""
        try:
            channel_id = get_channel_id(guild_id)
            if not channel_id:
                print(f"No channel configured for guild {guild_id}")
                return
            
            channel = self.bot.get_channel(channel_id)
            if not channel:
                print(f"Could not find channel with ID {channel_id}")
                return
            
            # Delete previous message if it exists
            last_message_id = get_last_message_id(guild_id)
            if last_message_id:
                try:
                    last_message = await channel.fetch_message(last_message_id)
                    await last_message.delete()
                    print(f"Deleted previous message {last_message_id}")
                except discord.NotFound:
                    print(f"Previous message {last_message_id} not found")
                except Exception as e:
                    print(f"Error deleting previous message: {e}")
            
            # Load timer data
            with open('timestamp_data.json', 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            timer_data = data['timer_data']
            
            # Filter out expired timers older than 24 hours (or 2 weeks for extractions)
            filtered_timer_data = filter_recent_expired_timers(
                timer_data, 
                hours_threshold=24, 
                extraction_hours_threshold=336  # 2 weeks
            )
            
            # Create embed
            embed = discord.Embed(
                title="🕐 Limbus Company Countdown Update",
                description=f"Last updated: <t:{int(datetime.now().timestamp())}:F>",
                color=0x00ff00
            )
            
            # Categorize timers by container and status
            upcoming_active = []
            upcoming_expired = []
            events_active = []
            events_expired = []
            extractions_active = []
            extractions_expired = []
            current_active = []
            current_expired = []
            
            # Debug: Print all timers and their categories
            print(f"\n=== TIMER CATEGORIZATION DEBUG ===")
            for timer in filtered_timer_data:
                if timer['has_timestamp'] and timer['timestamp_data']:
                    event_name = timer['event_name']
                    container_category = timer.get('container_category', 'Unknown')
                    container_id = timer.get('container_id', 'No ID')
                    print(f"Timer: {event_name} | Category: {container_category} | Container ID: {container_id}")
            print("================================\n")
            
            for timer in filtered_timer_data:
                if timer['has_timestamp'] and timer['timestamp_data']:
                    timestamp = timer['timestamp_data'].get('timestamp')
                    if timestamp:
                        current_time = datetime.now().timestamp()
                        is_expired = timestamp <= current_time
                        
                        # Categorize by container category
                        container_category = timer.get('container_category', 'Unknown')
                        
                        if container_category == "UPCOMING":
                            if is_expired:
                                upcoming_expired.append(timer)
                            else:
                                upcoming_active.append(timer)
                        elif container_category == "EVENTS":
                            if is_expired:
                                events_expired.append(timer)
                            else:
                                events_active.append(timer)
                        elif container_category == "EXTRACTIONS":
                            if is_expired:
                                extractions_expired.append(timer)
                            else:
                                extractions_active.append(timer)
                        elif container_category == "CURRENT":
                            if is_expired:
                                current_expired.append(timer)
                            else:
                                current_active.append(timer)
            
            # Add UPCOMING section
            if upcoming_active or upcoming_expired:
                upcoming_text = ""
                
                # Active upcoming timers
                if upcoming_active:
                    upcoming_text += "**🟢 Active:**\n"
                    for timer in upcoming_active:
                        event_name = timer['event_name']
                        timestamp = timer['timestamp_data']['timestamp']
                        relative_time = f"<t:{timestamp}:R>"
                        full_time = f"<t:{timestamp}:F>"
                        upcoming_text += f"• **{event_name}**\n"
                        upcoming_text += f"  Ends: {relative_time}\n"
                        upcoming_text += f"  Full: {full_time}\n\n"
                
                # Expired upcoming timers
                if upcoming_expired:
                    upcoming_text += "**✅ Completed:**\n"
                    for timer in upcoming_expired:
                        event_name = timer['event_name']
                        timestamp = timer['timestamp_data']['timestamp']
                        relative_time = f"<t:{timestamp}:R>"
                        upcoming_text += f"• **{event_name}** - {relative_time}\n"
                
                embed.add_field(
                    name=f"📅 UPCOMING ({len(upcoming_active) + len(upcoming_expired)})",
                    value=upcoming_text[:1024] if len(upcoming_text) <= 1024 else upcoming_text[:1021] + "...",
                    inline=False
                )
            else:
                embed.add_field(
                    name="📅 UPCOMING (0)",
                    value="*No upcoming events at the moment*",
                    inline=False
                )
            
            # Add EVENTS section
            if events_active or events_expired:
                events_text = ""
                
                # Active event timers
                if events_active:
                    events_text += "**🟢 Active:**\n"
                    for timer in events_active:
                        event_name = timer['event_name']
                        timestamp = timer['timestamp_data']['timestamp']
                        relative_time = f"<t:{timestamp}:R>"
                        full_time = f"<t:{timestamp}:F>"
                        events_text += f"• **{event_name}**\n"
                        events_text += f"  Ends: {relative_time}\n"
                        events_text += f"  Full: {full_time}\n\n"
                
                # Expired event timers
                if events_expired:
                    events_text += "**🔴 Expired:**\n"
                    for timer in events_expired:
                        event_name = timer['event_name']
                        timestamp = timer['timestamp_data']['timestamp']
                        relative_time = f"<t:{timestamp}:R>"
                        events_text += f"• **{event_name}** - {relative_time}\n"
                
                embed.add_field(
                    name=f"🎮 EVENTS ({len(events_active) + len(events_expired)})",
                    value=events_text[:1024] if len(events_text) <= 1024 else events_text[:1021] + "...",
                    inline=False
                )
            else:
                embed.add_field(
                    name="🎮 EVENTS (0)",
                    value="*No events at the moment*",
                    inline=False
                )
            
            # Add EXTRACTIONS section
            if extractions_active or extractions_expired:
                extractions_text = ""
                
                # Active extraction timers
                if extractions_active:
                    extractions_text += "**🟢 Active:**\n"
                    for timer in extractions_active:
                        event_name = timer['event_name']
                        timestamp = timer['timestamp_data']['timestamp']
                        relative_time = f"<t:{timestamp}:R>"
                        full_time = f"<t:{timestamp}:F>"
                        extractions_text += f"• **{event_name}**\n"
                        extractions_text += f"  Ends: {relative_time}\n"
                        extractions_text += f"  Full: {full_time}\n\n"
                
                # Expired extraction timers
                if extractions_expired:
                    extractions_text += "**� Active:**\n"
                    for timer in extractions_expired:
                        event_name = timer['event_name']
                        timestamp = timer['timestamp_data']['timestamp']
                        relative_time = f"<t:{timestamp}:R>"
                        extractions_text += f"• **{event_name}** - Active since {relative_time}\n"
                
                embed.add_field(
                    name=f"🎰 EXTRACTIONS ({len(extractions_active) + len(extractions_expired)})",
                    value=extractions_text[:1024] if len(extractions_text) <= 1024 else extractions_text[:1021] + "...",
                    inline=False
                )
            else:
                embed.add_field(
                    name="🎰 EXTRACTIONS (0)",
                    value="*No extractions at the moment*",
                    inline=False
                )
            
            # Add CURRENT section
            if current_active or current_expired:
                current_text = ""
                
                # Active current timers
                if current_active:
                    current_text += "**🟢 Active:**\n"
                    for timer in current_active:
                        event_name = timer['event_name']
                        timestamp = timer['timestamp_data']['timestamp']
                        relative_time = f"<t:{timestamp}:R>"
                        full_time = f"<t:{timestamp}:F>"
                        current_text += f"• **{event_name}**\n"
                        current_text += f"  Ends: {relative_time}\n"
                        current_text += f"  Full: {full_time}\n\n"
                
                # Expired current timers
                if current_expired:
                    current_text += "**🔴 Expired:**\n"
                    for timer in current_expired:
                        event_name = timer['event_name']
                        timestamp = timer['timestamp_data']['timestamp']
                        relative_time = f"<t:{timestamp}:R>"
                        current_text += f"• **{event_name}** - {relative_time}\n"
                
                embed.add_field(
                    name=f"⚡ CURRENT ({len(current_active) + len(current_expired)})",
                    value=current_text[:1024] if len(current_text) <= 1024 else current_text[:1021] + "...",
                    inline=False
                )
            else:
                embed.add_field(
                    name="⚡ CURRENT (0)",
                    value="*No current events at the moment*",
                    inline=False
                )
            
            # Add footer
            embed.set_footer(text=f"Next update in {UPDATE_INTERVAL_HOURS} hours | Expired timers older than 24h are hidden")
            
            # Send the new message and save its ID
            message = await channel.send(embed=embed)
            set_last_message_id(guild_id, message.id)
            print(f"Sent timer update to guild {guild_id}, message ID: {message.id}")
            
        except Exception as e:
            print(f"Error sending timer update to guild {guild_id}: {e}")

@bot.event
async def on_ready():
    """Called when bot is ready"""
    if bot.user:
        print(f'🤖 Bot is ready! Logged in as {bot.user.name}')
        print(f'🆔 Bot ID: {bot.user.id}')
    else:
        print("Bot user not found.")
    print('='*50)
    print('Slash Commands:')
    print('/setchannel - Set the channel for timer updates')
    print('/test - Send a test timer message')
    print('/update - Manually trigger an update')
    print('/refresh - Refresh timer data from website')
    print('='*50)
    
    # Load and display channel configuration
    config = load_channel_config()
    print(f"Configured servers: {len(config)}")
    for guild_id_str, guild_config in config.items():
        print(f"  Guild {guild_id_str}: Channel {guild_config['channel_id']}")

@bot.event
async def on_command_error(ctx, error):
    """Handle command errors"""
    if isinstance(error, commands.MissingPermissions):
        await ctx.send("❌ You don't have permission to use this command!")
    elif isinstance(error, commands.CommandNotFound):
        await ctx.send("❌ Command not found. Use slash commands instead.")
    else:
        await ctx.send(f"❌ An error occurred: {error}")

# Add the cog to the bot
# Run the bot
async def main():
    if not BOT_TOKEN:
        print("❌ ERROR: DISCORD_TOKEN not found in environment variables.")
        print("Please ensure a .env file exists in the same directory as the bot and contains: DISCORD_TOKEN='your_token_here'")
        return
    
    async with bot:
        await bot.start(BOT_TOKEN)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("Bot shutting down...")
