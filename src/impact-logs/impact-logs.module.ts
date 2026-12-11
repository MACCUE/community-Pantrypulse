import { Module } from '@nestjs/common';
import { PrismaModule } from '../prisma/prisma.module';
import { ImpactLogsController } from './impact-logs.controller';
import { ImpactLogsService } from './impact-logs.service';

@Module({
  imports: [PrismaModule],
  controllers: [ImpactLogsController],
  providers: [ImpactLogsService],
  exports: [ImpactLogsService],
})
export class ImpactLogsModule {}