/*
 * Copyright © 2021 J. Steven Perry
 * All rights reserved.
 */

package com.jstevenperry.sportsnet.nfl.service;

import com.jstevenperry.sportsnet.framework.dto.TournamentSimulationDto;
import com.jstevenperry.sportsnet.framework.exception.BadRequestException;
import com.jstevenperry.sportsnet.framework.persistence.SeasonDataDao;
import com.jstevenperry.sportsnet.framework.persistence.TournamentParticipantDao;
import com.jstevenperry.sportsnet.framework.service.AbstractTournamentRunnerService;
import com.jstevenperry.sportsnet.nfl.config.NflNetworkProperties;
import com.jstevenperry.sportsnet.nfl.config.NflNetworkUtils;
import com.jstevenperry.sportsnet.nfl.config.SportsnetProperties;
import com.jstevenperry.sportsnet.nfl.model.NflSeasonData;
import com.jstevenperry.sportsnet.nfl.service.plugins.NflTournamentPlugin2006;
import com.jstevenperry.sportsnet.nfl.service.plugins.NflTournamentPlugin2007;
import com.jstevenperry.sportsnet.nfl.service.plugins.NflTournamentPlugin2008;
import com.jstevenperry.sportsnet.nfl.service.plugins.NflTournamentPlugin2009;
import com.jstevenperry.sportsnet.nfl.service.plugins.NflTournamentPlugin2018;
import com.jstevenperry.sportsnet.nfl.service.plugins.NflTournamentPlugin2019;
import com.jstevenperry.sportsnet.nfl.service.plugins.NflTournamentPlugin2020;
import com.jstevenperry.sportsnet.nfl.service.plugins.NflTournamentPlugin2021;
import com.jstevenperry.sportsnet.nfl.service.plugins.NflTournamentPlugin2022;
import com.jstevenperry.sportsnet.nfl.service.plugins.NflTournamentPlugin2023;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.InitializingBean;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

import java.util.List;
import java.util.UUID;

@Service
public class NflTournamentRunnerService extends AbstractTournamentRunnerService<NflSeasonData> implements InitializingBean {

    private static final Logger log = LoggerFactory.getLogger(NflTournamentRunnerService.class);

    private final SeasonDataDao<NflSeasonData> seasonDataDao;
    private final SportsnetProperties sportsnetProperties;
    private final NflNetworkProperties networkProperties;

    private final UUID serviceId;

    public NflTournamentRunnerService(@Qualifier("nflSeasonDataDao") final SeasonDataDao<NflSeasonData> seasonDataDao,
                                      @Qualifier("nflTournamentParticipantDao") final TournamentParticipantDao tournamentParticipantDao,
                                      @Qualifier("nflNetworkUtils") final NflNetworkUtils networkUtils,
                                      final SportsnetProperties sportsnetProperties,
                                      final NflNetworkProperties networkProperties) {
        super(seasonDataDao, tournamentParticipantDao, networkUtils, sportsnetProperties, networkProperties);
        this.seasonDataDao = seasonDataDao;
        this.sportsnetProperties = sportsnetProperties;
        this.networkProperties = networkProperties;
        this.serviceId = UUID.randomUUID();
    }

    @Override
    public void afterPropertiesSet() {
        loadPlugins();
    }

    private void loadPlugins() {
        //
        // Add plugins here
        //
        super.getPluginMap().put(2006, new NflTournamentPlugin2006(seasonDataDao));
        super.getPluginMap().put(2007, new NflTournamentPlugin2007(seasonDataDao));
        super.getPluginMap().put(2008, new NflTournamentPlugin2008(seasonDataDao));
        super.getPluginMap().put(2009, new NflTournamentPlugin2009(seasonDataDao));
        super.getPluginMap().put(2021, new NflTournamentPlugin2021(seasonDataDao));
        super.getPluginMap().put(2022, new NflTournamentPlugin2022(seasonDataDao));
        super.getPluginMap().put(2023, new NflTournamentPlugin2023(seasonDataDao));
        // Bracket-producing plugins
        super.getPluginMap().put(2018, new NflTournamentPlugin2018(seasonDataDao));
        super.getPluginMap().put(2019, new NflTournamentPlugin2019(seasonDataDao));
        super.getPluginMap().put(2020, new NflTournamentPlugin2020(seasonDataDao));
    }

    @Override
    public List<Double> seasonDataAsDoubleList(final NflSeasonData seasonData, final Double resultClass, final boolean isTraining) {
        return NflSeasonData.asDoubleList(seasonData, resultClass, isTraining);
    }

    @Override
    public String getNetworkType() {
        return NflNetworkUtils.NETWORK_TYPE;
    }

    @Override
    protected String getSportsSpecificUri() {
        return sportsnetProperties.getSportsnetNflUri();
    }

    @Override
    protected UUID getServiceId() {
        return this.serviceId;
    }

    @Override
    protected String getSport() {
        return networkProperties.getSport();
    }

    @Override
    public void validateParametersOrError(final TournamentSimulationDto tournamentSimulationDto) {
        //
        if (tournamentSimulationDto.getTournamentYear() == null) {
            String errorMessage = "Tournament Year cannot be null";
            log.error("validateParametersOrError(): {}", errorMessage);
            throw new BadRequestException(errorMessage);
        }
    }

}
