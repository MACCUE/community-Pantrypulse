import { Body, Controller, Get, Param, Post } from '@nestjs/common';
import { CreateImpactLogDto } from './dto/create-impact-log.dto';
import { ImpactLogsService } from './impact-logs.service';

@Controller('impact-logs')
export class ImpactLogsController {
  constructor(private readonly impactLogsService: ImpactLogsService) {}

  @Get('summary')
  summary() {
    return this.impactLogsService.summary();
  }

  @Post()
  create(@Body() dto: CreateImpactLogDto) {
    return this.impactLogsService.create(dto);
  }

  @Get()
  findAll() {
    return this.impactLogsService.findAll();
  }

  @Get(':id')
  findOne(@Param('id') id: string) {
    return this.impactLogsService.findOne(id);
  }
}