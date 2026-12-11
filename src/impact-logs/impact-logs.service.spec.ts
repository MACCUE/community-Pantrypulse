import { NotFoundException } from '@nestjs/common';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { PrismaService } from '../prisma/prisma.service';
import { ImpactLogsService } from './impact-logs.service';

describe('ImpactLogsService', () => {
  let service: ImpactLogsService;
  let prisma: {
    impactLog: {
      create: ReturnType<typeof vi.fn>;
      findMany: ReturnType<typeof vi.fn>;
      findUnique: ReturnType<typeof vi.fn>;
    };
  };

  beforeEach(() => {
    prisma = {
      impactLog: {
        create: vi.fn(),
        findMany: vi.fn(),
        findUnique: vi.fn(),
      },
    };

    service = new ImpactLogsService(prisma as unknown as PrismaService);
  });

  it('creates an impact log record', async () => {
    const dto = {
      listingId: 'listing-1',
      reservationId: 'res-1',
      estimatedKgSaved: 2.5,
      estimatedMealsEquiv: 10,
    };
    const created = { id: 'log-1', ...dto, recordedAt: new Date() };
    prisma.impactLog.create.mockResolvedValue(created);

    const result = await service.create(dto);

    expect(result).toEqual(created);
    expect(prisma.impactLog.create).toHaveBeenCalledWith({ data: dto });
  });

  it('lists impact logs ordered by recordedAt descending', async () => {
    const logs = [{ id: 'log-1', estimatedKgSaved: 2.5, estimatedMealsEquiv: 10 }];
    prisma.impactLog.findMany.mockResolvedValue(logs);

    const result = await service.findAll();

    expect(result).toEqual(logs);
    expect(prisma.impactLog.findMany).toHaveBeenCalledWith({
      orderBy: { recordedAt: 'desc' },
    });
  });

  it('throws NotFoundException when impact log is not found', async () => {
    prisma.impactLog.findUnique.mockResolvedValue(null);

    await expect(service.findOne('missing-id')).rejects.toThrow(NotFoundException);
  });
});