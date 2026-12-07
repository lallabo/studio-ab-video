"""RIFE 4.25 (solo calcolo dei fotogrammi intermedi), dal progetto Practical-RIFE.

Copyright (c) 2021 hzwer — licenza MIT (https://github.com/hzwer/Practical-RIFE).
Il codice è incluso qui, già verificato, così sul motore non viene eseguito codice scaricato:
da Internet arrivano solo i pesi (flownet.pkl), caricati in modalità sicura e controllati con l'impronta SHA-256.
"""
import torch
import torch.nn as nn
import torch.nn.functional as F

_GRID = {}


def warp(inp, flow):
    k = (str(flow.device), str(flow.size()))
    if k not in _GRID:
        hor = torch.linspace(-1.0, 1.0, flow.shape[3], device=flow.device).view(
            1, 1, 1, flow.shape[3]).expand(flow.shape[0], -1, flow.shape[2], -1)
        ver = torch.linspace(-1.0, 1.0, flow.shape[2], device=flow.device).view(
            1, 1, flow.shape[2], 1).expand(flow.shape[0], -1, -1, flow.shape[3])
        _GRID[k] = torch.cat([hor, ver], 1)
    flow = torch.cat([flow[:, 0:1] / ((inp.shape[3] - 1.0) / 2.0),
                      flow[:, 1:2] / ((inp.shape[2] - 1.0) / 2.0)], 1)
    g = (_GRID[k].to(inp.dtype) + flow).permute(0, 2, 3, 1)
    return F.grid_sample(inp, g, mode="bilinear", padding_mode="border", align_corners=True)


def conv(i, o, k=3, s=1, p=1, d=1):
    return nn.Sequential(nn.Conv2d(i, o, k, s, p, dilation=d, bias=True), nn.LeakyReLU(0.2, True))


class Head(nn.Module):
    def __init__(self):
        super().__init__()
        self.cnn0 = nn.Conv2d(3, 16, 3, 2, 1)
        self.cnn1 = nn.Conv2d(16, 16, 3, 1, 1)
        self.cnn2 = nn.Conv2d(16, 16, 3, 1, 1)
        self.cnn3 = nn.ConvTranspose2d(16, 4, 4, 2, 1)
        self.relu = nn.LeakyReLU(0.2, True)

    def forward(self, x):
        x = self.relu(self.cnn0(x))
        x = self.relu(self.cnn1(x))
        x = self.relu(self.cnn2(x))
        return self.cnn3(x)


class ResConv(nn.Module):
    def __init__(self, c, dilation=1):
        super().__init__()
        self.conv = nn.Conv2d(c, c, 3, 1, dilation, dilation=dilation, groups=1)
        self.beta = nn.Parameter(torch.ones((1, c, 1, 1)), requires_grad=True)
        self.relu = nn.LeakyReLU(0.2, True)

    def forward(self, x):
        return self.relu(self.conv(x) * self.beta + x)


class IFBlock(nn.Module):
    def __init__(self, in_planes, c=64):
        super().__init__()
        self.conv0 = nn.Sequential(conv(in_planes, c // 2, 3, 2, 1), conv(c // 2, c, 3, 2, 1))
        self.convblock = nn.Sequential(*[ResConv(c) for _ in range(8)])
        self.lastconv = nn.Sequential(nn.ConvTranspose2d(c, 4 * 13, 4, 2, 1), nn.PixelShuffle(2))

    def forward(self, x, flow=None, scale=1):
        x = F.interpolate(x, scale_factor=1.0 / scale, mode="bilinear", align_corners=False)
        if flow is not None:
            flow = F.interpolate(flow, scale_factor=1.0 / scale, mode="bilinear", align_corners=False) / scale
            x = torch.cat((x, flow), 1)
        feat = self.convblock(self.conv0(x))
        tmp = F.interpolate(self.lastconv(feat), scale_factor=scale, mode="bilinear", align_corners=False)
        return tmp[:, :4] * scale, tmp[:, 4:5], tmp[:, 5:]


class IFNet(nn.Module):
    def __init__(self):
        super().__init__()
        self.block0 = IFBlock(7 + 8, c=192)
        self.block1 = IFBlock(8 + 4 + 8 + 8, c=128)
        self.block2 = IFBlock(8 + 4 + 8 + 8, c=96)
        self.block3 = IFBlock(8 + 4 + 8 + 8, c=64)
        self.block4 = IFBlock(8 + 4 + 8 + 8, c=32)
        self.encode = Head()

    def forward(self, img0, img1, timestep=0.5, scale=1.0):
        scales = [16 / scale, 8 / scale, 4 / scale, 2 / scale, 1 / scale]
        ts = (img0[:, :1].clone() * 0 + 1) * timestep
        f0, f1 = self.encode(img0), self.encode(img1)
        blocks = [self.block0, self.block1, self.block2, self.block3, self.block4]
        flow = mask = feat = None
        w0, w1 = img0, img1
        for i, blk in enumerate(blocks):
            if flow is None:
                flow, mask, feat = blk(torch.cat((img0, img1, f0, f1, ts), 1), None, scale=scales[i])
            else:
                wf0, wf1 = warp(f0, flow[:, :2]), warp(f1, flow[:, 2:4])
                fd, mask, feat = blk(torch.cat((w0, w1, wf0, wf1, ts, mask, feat), 1), flow, scale=scales[i])
                flow = flow + fd
            w0, w1 = warp(img0, flow[:, :2]), warp(img1, flow[:, 2:4])
        m = torch.sigmoid(mask)
        return w0 * m + w1 * (1 - m)


def load(path, device):
    net = IFNet()
    sd = torch.load(path, map_location="cpu", weights_only=True)
    sd = {k.replace("module.", ""): v for k, v in sd.items()}
    sd = {k: v for k, v in sd.items() if not k.startswith(("teacher", "caltime"))}
    missing, unexpected = net.load_state_dict(sd, strict=False)
    if missing:
        raise RuntimeError(f"pesi RIFE incompleti: {missing[:5]}")
    return net.to(device).eval()
