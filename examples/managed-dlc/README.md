# DLC 授权示例

这个玩法需要宿主 API 1.6.0。默认只将子涵 DLC 列为可选项，未拥有时也可以打开示例。进入玩法时会查询一次，点击「重新查询」可以再次读取。授权变化时，页面通过 `dlc_changed` 更新，无需重开玩法。

在仓库根目录运行以下命令。将 `preview.png` 换成你的预览图，输出目录须尚未创建。

```sh
dotnet build examples/managed-dlc/DlcStatusMod.csproj -c Release
python3 package_workshop.py \
  --dll examples/managed-dlc/bin/Release/net8.0/Jiahao.Example.DlcStatusMod.dll \
  --id dlc_status --title "DLC 授权示例" --preview preview.png \
  --optional-dlc 5251570 --output dlc-status-package
```

在支持 API 1.6.0 的游戏里导入并启用该包，从「玩点啥」进入。要测试整包限制，请在打包时另加 `--required-dlc 5066260` 并使用新的输出目录。游戏只有在确认拥有支持者 DLC 后才会加载这个包的 DLL。

[中文接口说明](../../host-api.md#workshop-dlc) · [English reference](../../host-api.en.md#workshop-dlc)
