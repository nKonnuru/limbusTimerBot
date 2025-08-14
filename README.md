# Limbus Company Timer Bot

This is a simple Discord bot that scrapes timer information from the [Limbus Company Countdown](https://lcbcountdown.carrd.co/) website and displays it in a Discord channel.

## Slash Commands

Here are the available slash commands:

*   `/setchannel`
    *   Sets the channel where the bot will send timer updates. You must have administrator permissions to use this command.

*   `/test`
    *   Sends a test message to the configured channel to ensure the bot is working correctly.

*   `/update`
    *   Manually triggers an update to the timer message in the configured channel. You must have administrator permissions to use this command.

*   `/refresh`
    *   Manually refreshes the timer data from the website and sends an updated message. You must have administrator permissions to use this command.
