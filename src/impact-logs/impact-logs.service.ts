import { Injectable, NotFoundException } from '@nestjs/common';
import { PrismaService } from '../prisma/prisma.service';
import { CreateImpactLogDto } from './dto/create-impact-log.dto';

@Injectable()
export class ImpactLogsService {
  constructor(private readonly prisma: PrismaService) {}

  async create(dto: CreateImpactLogDto) {
    return this.prisma.impactLog.create({
      data: {
        listingId: dto.listingId,
        reservationId: dto.reservationId,
        estimatedKgSaved: dto.estimatedKgSaved,
        estimatedMealsEquiv: dto.estimatedMealsEquiv,
      },
    });
  }

  async findAll() {
    return this.prisma.impactLog.findMany({
      orderBy: { recordedAt: 'desc' },
    });
  }

  async findOne(id: string) {
    const log = await this.prisma.impactLog.findUnique({
      where: { id },
    });

    if (!log) {
      throw new NotFoundException(`ImpactLog with id ${id} not found`);
    }

    return log;
  }

  async summary() {
    const result = await this.prisma.impactLog.aggregate({
      _sum: {
        estimatedKgSaved: true,
        estimatedMealsEquiv: true,
      },
      _count: { _all: true },
    });

    return {
      completedPickups: result._count._all,
      estimatedKgSaved: result._sum.estimatedKgSaved ?? 0,
      estimatedMealsEquiv: result._sum.estimatedMealsEquiv ?? 0,
    };
  }
}