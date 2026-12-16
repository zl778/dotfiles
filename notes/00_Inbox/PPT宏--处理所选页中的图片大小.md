---
date: 2026-12-05
tags:
  - r/tools/PPT
aliases:
  - powerpoint 图片
id: 20261205232730
---
```
Option Explicit

Public Sub ResizeSelectedSlidesPicturesInteractive()
    Const POINTS_PER_CM As Double = 72# / 2.54

    Dim selectedSlides As SlideRange
    Dim sld As Slide
    Dim shp As Shape
    Dim choice As VbMsgBoxResult
    Dim inputSize As String
    Dim sizeCm As Double
    Dim targetPoints As Single
    Dim resizeByHeight As Boolean
    Dim resizedCount As Long
    Dim failedCount As Long
    Dim resultMessage As String

    If Application.Windows.Count = 0 Then
        MsgBox "请先打开要处理的演示文稿。", vbExclamation
        Exit Sub
    End If

    If ActiveWindow.Selection.Type <> ppSelectionSlides Then
        MsgBox "请先在左侧缩略图栏选中要处理的幻灯片。", vbExclamation
        Exit Sub
    End If

    Set selectedSlides = ActiveWindow.Selection.SlideRange

    choice = MsgBox( _
        "将调整所选 " & selectedSlides.Count & " 页幻灯片中的图片。" & _
        vbCrLf & vbCrLf & _
        "是 = 统一高度" & vbCrLf & _
        "否 = 统一宽度" & vbCrLf & _
        "取消 = 退出", _
        vbYesNoCancel Or vbQuestion, "批量调整所选页的图片")

    If choice = vbCancel Then Exit Sub
    resizeByHeight = (choice = vbYes)

    If resizeByHeight Then
        inputSize = InputBox("请输入目标高度（厘米）。", "统一图片高度", "5")
    Else
        inputSize = InputBox("请输入目标宽度（厘米）。", "统一图片宽度", "8")
    End If

    inputSize = Trim$(inputSize)
    If Len(inputSize) = 0 Then Exit Sub

    On Error GoTo InvalidSize
    If Not IsNumeric(inputSize) Then GoTo InvalidSize

    sizeCm = CDbl(inputSize)
    If sizeCm <= 0 Then GoTo InvalidSize

    targetPoints = CSng(sizeCm * POINTS_PER_CM)
    If targetPoints <= 0 Then GoTo InvalidSize
    On Error GoTo 0

    For Each sld In selectedSlides
        For Each shp In sld.Shapes
            ResizePictureOnSelectedSlide shp, resizeByHeight, targetPoints, _
                                         resizedCount, failedCount
        Next shp
    Next sld

    resultMessage = "所选幻灯片共 " & selectedSlides.Count & " 页。" & vbCrLf

    If failedCount > 0 Then
        MsgBox resultMessage & "已调整 " & resizedCount & " 张图片，" & _
               failedCount & " 张调整失败。", vbExclamation
    ElseIf resizedCount = 0 Then
        MsgBox resultMessage & "所选页中未找到可调整的图片。", vbInformation
    Else
        MsgBox resultMessage & "已调整 " & resizedCount & " 张图片。", vbInformation
    End If

    Exit Sub

InvalidSize:
    MsgBox "请输入大于 0 的有效尺寸，例如 5 或 7.5。", vbExclamation
End Sub

Private Sub ResizePictureOnSelectedSlide(ByVal shp As Shape, _
                                         ByVal resizeByHeight As Boolean, _
                                         ByVal targetPoints As Single, _
                                         ByRef resizedCount As Long, _
                                         ByRef failedCount As Long)
    Dim itemIndex As Long
    Dim shapeKind As MsoShapeType

    If shp.Type = msoGroup Then
        For itemIndex = 1 To shp.GroupItems.Count
            ResizePictureOnSelectedSlide shp.GroupItems(itemIndex), _
                                         resizeByHeight, targetPoints, _
                                         resizedCount, failedCount
        Next itemIndex
        Exit Sub
    End If

    shapeKind = shp.Type
    If shapeKind = msoPlaceholder Then
        shapeKind = shp.PlaceholderFormat.ContainedType
    End If

    If shapeKind <> msoPicture And shapeKind <> msoLinkedPicture Then Exit Sub

    On Error GoTo ResizeFailed
    shp.LockAspectRatio = msoTrue

    If resizeByHeight Then
        shp.Height = targetPoints
    Else
        shp.Width = targetPoints
    End If

    resizedCount = resizedCount + 1
    Exit Sub

ResizeFailed:
    failedCount = failedCount + 1
End Sub
```
运行时，选择 **「是」统一高度**或**「否」统一宽度**，再输入目标尺寸（厘米）。每张图片都会保持原有宽高比。
宏会处理所选页中的普通图片、链接图片、组合内的图片，以及图片占位符中已插入的图片。