# 动画桌宠

本例要求游戏提供 SDK API 1.4.0，并在 `Describe()` 中通过 `WorkshopHost.TypedApiVersion` 声明。方法和参数的中文说明可在 IDE 提示中查看。

提供两个同尺寸 PNG 帧，分别作为 `PetIdleFrame` 和 `PetStepFrame`。示例把它们嵌入批准的 DLL，注册循环待机和两个动作，再临时替换桌宠表现。宿主会保留当前使用的人物，恢复或关闭玩法后会重新显示该人物。

```sh
dotnet build examples/managed-animated-pet/AnimatedPetMod.csproj -c Release \
  -p:PetIdleFrame=/absolute/path/idle.png \
  -p:PetStepFrame=/absolute/path/step.png
```

批准输出的 `Jiahao.Example.AnimatedPetMod.dll` 后，从「玩」菜单打开「动画桌宠」。作者可以把 `Frames` 换成更多资源 ID，并逐帧指定 `DurationsMs`。这些资源必须在 `WorkshopModDefinition.Assets` 中声明。
