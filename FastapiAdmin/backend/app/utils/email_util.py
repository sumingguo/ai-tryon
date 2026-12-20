"""邮件发送工具"""
import html
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from app.config.setting import settings
from app.core.logger import log


class EmailUtil:
    """邮件发送工具类"""

    @staticmethod
    def send_email(
        to_email: str,
        subject: str,
        content: str,
        html: bool = False,
        from_email: str | None = None,
        from_name: str | None = None,
    ) -> bool:
        """
        发送邮件

        参数:
        - to_email: 收件人邮箱
        - subject: 邮件主题
        - content: 邮件内容
        - html: 是否为HTML格式
        - from_email: 发件人邮箱（默认使用配置中的邮箱）
        - from_name: 发件人名称（默认使用配置中的名称）

        返回:
        - bool: 是否发送成功
        """
        if not settings.EMAIL_ENABLE:
            log.warning("邮件功能未启用，跳过发送")
            return False

        try:
            # 创建邮件对象
            msg = MIMEMultipart("alternative")
            msg["Subject"] = subject
            msg["From"] = f"{from_name or settings.EMAIL_FROM_NAME} <{from_email or settings.EMAIL_FROM}>"
            msg["To"] = to_email

            # 添加邮件内容
            if html:
                msg.attach(MIMEText(content, "html", "utf-8"))
            else:
                msg.attach(MIMEText(content, "plain", "utf-8"))

            # 连接SMTP服务器并发送
            with smtplib.SMTP(settings.EMAIL_HOST, settings.EMAIL_PORT) as server:
                if settings.EMAIL_USE_TLS:
                    server.starttls()
                if settings.EMAIL_USER and settings.EMAIL_PASSWORD:
                    server.login(settings.EMAIL_USER, settings.EMAIL_PASSWORD)
                server.send_message(msg)

            log.info(f"邮件发送成功: {to_email} - {subject}")
            return True

        except Exception as e:
            log.error(f"邮件发送失败: {e!s}")
            return False

    @staticmethod
    def send_feedback_email(
        category: str,
        content: str,
        username: str,
        phone: str,
        image_urls: list[str] | None = None,
    ) -> bool:
        """
        发送问题反馈邮件给管理员

        参数:
        - category: 问题分类
        - content: 反馈内容
        - username: 用户名
        - phone: 注册手机号
        - image_urls: 图片URL列表

        返回:
        - bool: 是否发送成功
        """
        if not settings.EMAIL_ADMIN:
            log.error("管理员邮箱未配置，无法发送反馈邮件")
            return False

        # 构建邮件主题
        subject = f"问题反馈 - {category}"

        # 构建邮件内容
        email_content = f"""
问题反馈详情：

问题分类：{category}
反馈内容：
{content}

用户信息：
- 用户名：{username}
- 注册手机号：{phone}
"""

        # 如果有图片，添加到邮件内容中
        if image_urls:
            email_content += "\n\n附件图片：\n"
            for idx, url in enumerate(image_urls, 1):
                email_content += f"{idx}. {url}\n"

        # 构建HTML格式的邮件内容（更美观）
        html_content = f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <style>
        body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
        .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
        .header {{ background-color: #4CAF50; color: white; padding: 15px; text-align: center; }}
        .content {{ background-color: #f9f9f9; padding: 20px; margin-top: 10px; }}
        .field {{ margin-bottom: 15px; }}
        .label {{ font-weight: bold; color: #555; }}
        .value {{ margin-top: 5px; padding: 10px; background-color: white; border-left: 3px solid #4CAF50; }}
        .images {{ margin-top: 10px; }}
        .image-link {{ display: block; margin: 5px 0; color: #0066cc; text-decoration: none; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h2>问题反馈</h2>
        </div>
        <div class="content">
            <div class="field">
                <div class="label">问题分类：</div>
                <div class="value">{html.escape(category)}</div>
            </div>
            <div class="field">
                <div class="label">反馈内容：</div>
                <div class="value">{html.escape(content).replace(chr(13) + chr(10), '<br>').replace(chr(10), '<br>').replace(chr(13), '<br>')}</div>
            </div>
            <div class="field">
                <div class="label">用户信息：</div>
                <div class="value">
                    <p>用户名：{html.escape(username)}</p>
                    <p>注册手机号：{html.escape(phone)}</p>
                </div>
            </div>
"""

        if image_urls:
            html_content += """
            <div class="field">
                <div class="label">附件图片：</div>
                <div class="value images">
"""
            for idx, url in enumerate(image_urls, 1):
                html_content += f'                    <a href="{html.escape(url)}" target="_blank" class="image-link">{idx}. {html.escape(url)}</a>\n'
            html_content += """
                </div>
            </div>
"""

        html_content += """
        </div>
    </div>
</body>
</html>
"""

        return EmailUtil.send_email(
            to_email=settings.EMAIL_ADMIN,
            subject=subject,
            content=html_content,
            html=True,
        )
