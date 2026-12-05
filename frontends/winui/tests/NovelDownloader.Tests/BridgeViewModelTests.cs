using NovelDownloader.ViewModels;

namespace NovelDownloader.Tests;

/// <summary>
/// AI 联动页 VM (v1.44.4): 端口回填后监听地址必须同步刷新 ——
/// 此前只听 Port, 页面一直显示 http://127.0.0.1:0。
/// </summary>
public class BridgeViewModelTests
{
    [Fact]
    public void ApplyStartAck_UpdatesListenAddress()
    {
        var vm = new BridgeViewModel(settings: null);
        Assert.Equal("http://127.0.0.1:0", vm.ListenAddress);

        var changed = new List<string>();
        vm.PropertyChanged += (_, e) => changed.Add(e.PropertyName ?? "");

        vm.ApplyStartAck(7055, "tok", "2026-12-05 23:47:01");

        Assert.Equal("http://127.0.0.1:7055", vm.ListenAddress);
        Assert.Contains(nameof(BridgeViewModel.ListenAddress), changed);
        Assert.Contains(nameof(BridgeViewModel.Port), changed);
        Assert.True(vm.Running);
    }

    [Fact]
    public void ApplyStatusAck_UpdatesListenAddressToo()
    {
        var vm = new BridgeViewModel(settings: null);

        vm.ApplyStatusAck(enabled: true, port: 8123, token: "t", startedAt: "t0");

        Assert.Equal("http://127.0.0.1:8123", vm.ListenAddress);
        Assert.Equal(8123, vm.Port);
    }

    [Fact]
    public void ApplyStopAck_ResetsTokenDisplay()
    {
        var vm = new BridgeViewModel(settings: null);
        vm.ApplyStartAck(7055, "tok-value", "t0");

        vm.ApplyStopAck();

        Assert.False(vm.Running);
        Assert.Equal("—", vm.TokenDisplay);
    }
}
