import { Typography } from 'antd'

export function MentionHint() {
  return (
    <Typography.Text type="secondary">
      输入 @展示名，后接空格或标点可提醒对方；每条内容最多提醒 10 人。编辑内容不会再次提醒。
    </Typography.Text>
  )
}
