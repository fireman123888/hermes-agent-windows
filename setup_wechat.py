"""一键微信扫码连接 Hermes Agent"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from gateway.platforms.weixin import qr_login
from hermes_constants import get_hermes_home

async def main():
    hermes_home = str(get_hermes_home())
    print("=" * 60)
    print("  Hermes Agent → 微信 (iLink Bot) 连接")
    print("=" * 60)

    creds = await qr_login(hermes_home)

    if creds:
        print("\n" + "=" * 60)
        print("  ✅ 微信连接成功！")
        print(f"  Account ID: {creds.get('account_id')}")
        print(f"  User ID:    {creds.get('user_id')}")
        print("=" * 60)
        print("\n下一步：")
        print("  1. 在 ~/.hermes/.env 中确认 WEIXIN_ACCOUNT_ID")
        print("  2. 启动 gateway: python cli.py gateway")
    else:
        print("\n❌ 扫码登录失败，请重试")

asyncio.run(main())
